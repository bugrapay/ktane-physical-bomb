/*
 * KTANE - OYUN FIRMWARE'i v1.2 (butonlar kesmede okunuyor, kısa basışlar kaçmıyor)
 * PIC16F887 @ 8 MHz  |  MPLAB X + XC8  |  Proteus / EasyPIC 5
 *
 * Kaynaklar:
 *   - Pin haritası v2 (KTANE_Bilesen_Referansi.md, Bölüm 4B)
 *   - KTANE Bomba İmha Rehberi (KOM4670 Sürümü)  -> modül kuralları
 *   - KTANE PIC–Pi Haberleşme Protokolü            -> UART mesajları
 *
 * DURUM MAKİNESİ
 *   MENU      : pot1 = süre (3-10 dk), pot2 = zorluk; Simon'da Konami kodu;
 *               beyaz düğme = başla (6 kablo takılı olmalı)
 *   BEKLE     : START gönderildi, Pi'den SN/PIL/IND/KAB/BTN/SIM + GO bekleniyor
 *   GERI_SAY  : 3-2-1
 *   OYUN      : geri sayım + 4 modül
 *   BITTI     : WIN ya da BOOM; beyaz düğme = menüye dön
 *
 * ZAMANLAMA
 *   Timer1 kesmesi her 10 ms ("tick"). Oyun saniyesi de kesmede sayılır:
 *   her tick'te sec_acc += speed; 400'e ulaşınca 1 oyun saniyesi geçer.
 *   speed = 4 + hata  ->  hata yok: 1 sn, 1 hata: 0,8 sn (%25 hızlı) ...
 *
 * KESMELER
 *   Timer1 (10 ms): sayaç + ses + BUTONLAR (titreşim önleme ve basma/bırakma
 *                   kenarlarını kesme yakalar; ana döngü LCD'ye yazarken
 *                   meşgul olsa bile kısa bir basış kaybolmaz)
 *   RB0/INT (PCF #1 kablo değişti), UART RX (halka tampon)
 *
 * ÇAĞRI DERİNLİĞİ (önemli!)
 *   PIC16'nın donanım yığını yalnızca 8 seviye: her CALL bir seviye, kesme de
 *   bir seviye kullanır. 8'i aşınca dönüş adresleri bozulur ve program
 *   saçmalar (Proteus: "Stack overflow executing CALL"). Bu yüzden:
 *   - I2C adımları fonksiyon değil MAKRO (iç içe çağrı yok)
 *   - LCD'nin bir baytı tek bir I2C paketiyle gider (lcd_byte, derinlik 1)
 *   - Oyun bitişi modüllerin içinden değil, game_task'tan çağrılır (end_req)
 */

#pragma config FOSC = HS, WDTE = OFF, PWRTE = ON, MCLRE = ON
#pragma config CP = OFF, CPD = OFF, BOREN = ON, IESO = OFF, FCMEN = OFF
#pragma config LVP = OFF        // ŞART: RB3 (Simon mavi) normal pin olsun
#pragma config BOR4V = BOR40V, WRT = OFF

#define _XTAL_FREQ 8000000
#include <xc.h>
#include <string.h>

/* ======================= SABİTLER ======================= */
#define PCF_WIRES  0x20
#define PCF_LEDS   0x21
#define LCD_ADDR   0x27
#define LCD_RS 0x01
#define LCD_E  0x04
#define LCD_BL 0x08

// Tonlar (PR2, Timer2 prescaler 16): f = 125000 / (PR2 + 1)
#define T_K    238      // 523 Hz  kırmızı
#define T_Y    188      // 659 Hz  yeşil
#define T_M    158      // 784 Hz  mavi
#define T_S    118      // 1047 Hz sarı
#define T_TICK 62       // ~2 kHz  saniye tıkı
#define T_LOW  255      // 488 Hz  hata / patlama

// Durumlar
#define ST_MENU   0
#define ST_BEKLE  1
#define ST_GERI   2
#define ST_OYUN   3
#define ST_BITTI  4

// Modüller (sıra = PCF #2 LED çiftleri: P0/P1, P2/P3, P4/P5, P6/P7)
#define M_KAB 0
#define M_SIM 1
#define M_POT 2
#define M_BTN 3

// Butonlar (PORTB, basılı = 1 olacak şekilde çevrilmiş)
#define B_SIMON 0x1E    // RB1-RB4
#define B_ARC   0x20    // RB5

/* ======================= KESMEYLE PAYLAŞILANLAR ======================= */
volatile unsigned char rxb[32];
volatile unsigned char rx_head = 0, rx_tail = 0;
volatile unsigned char tick = 0;            // 10 ms'de bir artar (8 bit)
volatile unsigned int  t10 = 0;             // 10 ms sayacı (655 sn'de sarar)
volatile unsigned int  sec_acc = 0;
volatile unsigned char sec_flag = 0;        // bekleyen oyun saniyesi
volatile unsigned char speed = 0;           // 0 = saat durdu
volatile unsigned char tone_ticks = 0;      // >0 iken ses çalıyor
volatile unsigned char wire_flag = 0;
// Butonlar (RB1-RB5, basılı = 1): kesme günceller, main okuyup sıfırlar
volatile unsigned char k_now = 0, k_last = 0, k_press = 0, k_rel = 0;
volatile unsigned int  arc_t_down = 0, arc_t_up = 0;   // arcade basma/bırakma anı (t10)

/* ======================= OYUN DEĞİŞKENLERİ ======================= */
unsigned char state = ST_MENU;
unsigned char end_req = 0;
unsigned char ui_strikes = 0;   // hata göstergesi yeniden yazılsın      // 1 = kazandı, 2 = hata hakkı bitti (game_task bitirir)

// Pi'den gelen bomba
char sn[7];
unsigned char bat;
char ind[16];                   // ekrana basılacak hali: "*CAR FRK *BOB"
unsigned char kab;              // 1-6
unsigned char btn_color, btn_label, btn_strip;
char btn_action, btn_release;   // 'T'/'H' ; '0'-'9' / 'D'
unsigned char sim_vowel, sim_len;
unsigned char sim_seq[5];       // 0=K 1=Y 2=M 3=S
unsigned char got;              // alınan bilgiler (bit maskesi), 0x3F = tamam

// Menü / oyun ayarı
unsigned char sure_dk = 5, zorluk = 1, hak = 3;
unsigned char cheat = 0, konami_i = 0;
unsigned int  time_left;
unsigned char strikes;
unsigned char solved;           // bit = modül çözüldü
unsigned char red_t[4];         // kırmızı LED yanıp sönme süresi (tick)
unsigned char pcf_led_last = 0xFF;

// Butonlar (main'deki anlık kopya)
unsigned char btn_now = 0;
unsigned int  a_down, a_up;

// Kablolar
unsigned char wires = 0xFF, cut_mask = 0, sub_prev = 1;

// Devasa Düğme
unsigned char b_hold = 0, strip = 0;
unsigned int  b_t0;

// Simon
unsigned char sim_stage, sim_pos, sim_gest = 0, sim_led = 0;
unsigned char sim_k, sim_on;
unsigned int  sim_next, sim_last_in;

// Pot
unsigned char pot_wait = 0;
unsigned int  msg_t0;           // geçici LCD mesajı
unsigned char msg_on = 0;

// Hile
unsigned int  cheat_t0;
unsigned char cheat_hold = 0;

// Seri satır tamponu
char line[41];
unsigned char line_len = 0;
unsigned char resend_n;
unsigned int  wait_t0;

// Simon tablosu: map[sesli][hata 0..2][yanan] = basılacak   (0=K 1=Y 2=M 3=S)
const unsigned char sim_map[2][3][4] = {
    { {2, 1, 3, 0}, {0, 3, 2, 1}, {3, 2, 1, 0} },   // sesli harf YOK
    { {2, 3, 0, 1}, {3, 2, 1, 0}, {1, 3, 0, 2} }    // sesli harf VAR
};
const unsigned char sim_tone[4] = {T_K, T_Y, T_M, T_S};
const unsigned char konami[8]  = {2, 2, 1, 1, 0, 3, 0, 3};   // M M Y Y K S K S
const char *const mod_name[4]  = {"KAB", "SIM", "POT", "BTN"};
const char *const label_txt[4] = {"IPTAL ET", "PATLAT", "BASILI TUT", "BAS"};
const char *const zor_txt[3]   = {"KOLAY ", "NORMAL", "ZOR   "};

/* ======================= ZAMAN ======================= */
unsigned int now(void) {                // kesmeyle yarışmadan t10 oku
    unsigned int a;
    do { a = t10; } while (a != t10);
    return a;
}

/* ======================= I2C (zaman aşımlı, MAKRO) ======================= */
unsigned char i2c_err = 0;
#define I2C_WAIT(cond) { unsigned int _t = 0; \
    while (cond) { if (++_t == 0) { i2c_err = 1; break; } } }
#define I2C_IDLE()  I2C_WAIT((SSPCON2 & 0x1F) || (SSPSTAT & 0x04))
#define I2C_START() { I2C_IDLE(); SSPCON2bits.SEN = 1; I2C_WAIT(SSPCON2bits.SEN); }
#define I2C_STOP()  { I2C_IDLE(); SSPCON2bits.PEN = 1; I2C_WAIT(SSPCON2bits.PEN); }
#define I2C_WR(b)   { I2C_IDLE(); SSPBUF = (b); I2C_WAIT(SSPSTATbits.BF); I2C_IDLE(); }

void i2c_init(void) {
    TRISCbits.TRISC3 = 1; TRISCbits.TRISC4 = 1;
    SSPADD = 19; SSPSTAT = 0x80; SSPCON2 = 0x00; SSPCON = 0x28;
}
void pcf_write(unsigned char addr, unsigned char d) {
    if (i2c_err) return;
    I2C_START(); I2C_WR((unsigned char)(addr << 1)); I2C_WR(d); I2C_STOP();
}
unsigned char pcf_read(unsigned char addr) {
    unsigned char d;
    if (i2c_err) return 0xFF;
    I2C_START(); I2C_WR((unsigned char)((addr << 1) | 1));
    I2C_IDLE(); SSPCON2bits.RCEN = 1; I2C_WAIT(!SSPSTATbits.BF);
    d = SSPBUF;
    I2C_IDLE(); SSPCON2bits.ACKDT = 1; SSPCON2bits.ACKEN = 1; I2C_WAIT(SSPCON2bits.ACKEN);
    I2C_STOP();
    return d;
}

/* ======================= LCD ======================= */
// Bir LCD baytı = PCF'ye 4 yazma (üst yarım E=1, E=0; alt yarım E=1, E=0).
// Dördü TEK bir I2C paketinde gider: hem hızlı hem iç içe çağrı yok.
void lcd_byte(unsigned char v, unsigned char rs) {
    unsigned char hi = (unsigned char)((v & 0xF0) | LCD_BL | rs);
    unsigned char lo = (unsigned char)((unsigned char)(v << 4) | LCD_BL | rs);
    if (i2c_err) return;
    I2C_START(); I2C_WR(LCD_ADDR << 1);
    I2C_WR(hi | LCD_E); I2C_WR(hi); I2C_WR(lo | LCD_E); I2C_WR(lo);
    I2C_STOP();
    if (!rs && v < 4) __delay_ms(2);             // clear / home yavaş komutlar
}
#define lcd_cmd(c)  lcd_byte((c), 0)
#define lcd_char(c) lcd_byte((unsigned char)(c), LCD_RS)
#define lcd_clear() lcd_byte(0x01, 0)

const unsigned char lcd_row[4] = {0x00, 0x40, 0x14, 0x54};
void lcd_goto(unsigned char r, unsigned char c) { lcd_byte((unsigned char)(0x80 | (lcd_row[r] + c)), 0); }
void lcd_print(const char *s) { while (*s) lcd_byte((unsigned char)*s++, LCD_RS); }
void lcd_nib(unsigned char n) {                  // sadece açılışta (4-bit moda geçiş)
    unsigned char b = (unsigned char)((n << 4) | LCD_BL);
    pcf_write(LCD_ADDR, b | LCD_E);
    pcf_write(LCD_ADDR, b);
}
void lcd_init(void) {
    __delay_ms(50);
    lcd_nib(3); __delay_ms(5); lcd_nib(3); __delay_ms(1);
    lcd_nib(3); __delay_ms(1); lcd_nib(2);
    lcd_cmd(0x28); lcd_cmd(0x0C); lcd_cmd(0x06); lcd_clear();
}
// Satırı yaz ve 20 karaktere kadar boşlukla doldur (eski yazı kalmasın)
void lcd_line(unsigned char r, const char *s) {
    unsigned char n = 0;
    lcd_byte((unsigned char)(0x80 | lcd_row[r]), 0);
    while (*s && n < 20) { lcd_byte((unsigned char)*s++, LCD_RS); n++; }
    while (n++ < 20) lcd_byte(' ', LCD_RS);
}
void lcd_2d(unsigned char v) {
    lcd_byte((unsigned char)('0' + v / 10), LCD_RS);
    lcd_byte((unsigned char)('0' + v % 10), LCD_RS);
}

/* ======================= UART ======================= */
void uart_init(void) {
    TRISCbits.TRISC6 = 0; TRISCbits.TRISC7 = 1;
    BAUDCTL = 0; SPBRGH = 0; SPBRG = 51;        // 9600
    TXSTA = 0x24; RCSTA = 0x90;
}
void uart_putc(char c) { while (!PIR1bits.TXIF) continue; TXREG = c; }
void uart_print(const char *s) { while (*s) uart_putc(*s++); }
void uart_num(unsigned int v) {                 // başında sıfır olmadan
    char b[5]; unsigned char i = 0;
    do { b[i++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (i) uart_putc(b[--i]);
}
void uart_end(void) { uart_putc('\r'); uart_putc('\n'); }

/* ======================= ADC ======================= */
unsigned int adc_read(unsigned char ch) {
    ADCON0 = (unsigned char)(0x81 | (ch << 2));
    __delay_us(20);
    ADCON0bits.GO_nDONE = 1;
    while (ADCON0bits.GO_nDONE) continue;
    return ((unsigned int)ADRESH << 8) | ADRESL;
}
unsigned char pot_zone(unsigned char ch) { return (unsigned char)(adc_read(ch) / 103); }  // 0..9

/* ======================= SES (kesmeyle kendiliğinden susar) ======================= */
void tone_on(unsigned char pr2, unsigned char ticks) {
    PR2 = pr2;
    CCPR1L = (unsigned char)(((unsigned int)pr2 + 1) >> 1);   // %50
    T2CON = 0x06;
    CCP1CON = 0x0C;
    tone_ticks = ticks;                         // 0'a inince ISR susturur
}
void tone_wait(unsigned char pr2, unsigned char ticks) {    // bloklayan (sadece oyun dışı)
    tone_on(pr2, ticks);
    while (tone_ticks) continue;
    __delay_ms(30);
}

/* ======================= LED'LER ======================= */
// PORTD: RD0-RD3 Simon, RD4 arcade, RD5-RD7 şerit
void portd_update(unsigned char simon_leds, unsigned char arc) {
    PORTD = (unsigned char)((simon_leds & 0x0F) | (arc ? 0x10 : 0) | ((strip & 7) << 5));
}
// PCF #2: her modül için kırmızı (çift pin) ve yeşil (tek pin); 0 = yanar
void module_leds(void) {
    unsigned char v = 0xFF, i;
    for (i = 0; i < 4; i++) {
        if (solved & (1 << i)) v &= (unsigned char)~(2 << (2 * i));          // yeşil
        if (red_t[i] && ((red_t[i] >> 3) & 1)) v &= (unsigned char)~(1 << (2 * i));   // kırmızı yanıp söner
    }
    if (v != pcf_led_last) { pcf_led_last = v; pcf_write(PCF_LEDS, v); }
}

/* ======================= EKRAN PARÇALARI ======================= */
void show_time(void) {
    lcd_goto(0, 5);
    lcd_2d((unsigned char)(time_left / 60));
    lcd_char(':');
    lcd_2d((unsigned char)(time_left % 60));
}
void show_strikes(void) {
    unsigned char i;
    if (hak <= 1) return;                       // Zor: hata göstergesi yok
    lcd_goto(0, 11);
    lcd_print("HATA:");
    for (i = 0; i < hak - 1; i++) lcd_char(i < strikes ? 'X' : '_');
}
void show_label(void) {
    lcd_goto(3, 0);
    lcd_print("DUGME: ");
    lcd_print(label_txt[btn_label]);
    lcd_print("       ");                       // eski mesajın artığını sil
}
void draw_game(void) {
    lcd_clear();
    lcd_goto(0, 0); lcd_print("SURE");
    show_time();
    if (cheat) { lcd_goto(0, 10); lcd_char('.'); }   // sadece bizim bildiğimiz işaret
    show_strikes();
    lcd_goto(1, 0); lcd_print("SN:"); lcd_print(sn);
    lcd_goto(1, 12); lcd_print("PIL:"); lcd_char((char)('0' + bat));
    lcd_goto(2, 0); lcd_print("IND:"); lcd_print(ind);
    show_label();
}
void temp_msg(const char *s) { lcd_line(3, s); msg_on = 1; msg_t0 = now(); }

/* ======================= OYUN SONU ======================= */
void finish(unsigned char win, const char *why) {
    unsigned char i;
    speed = 0;
    uart_print(win ? "END:WIN," : "END:BOOM,");
    if (win) uart_num(time_left); else uart_print(why);
    uart_end();
    state = ST_BITTI;
    sim_led = 0; strip = 0;
    if (win) {
        for (i = 0; i < 4; i++) red_t[i] = 0;
        solved = 0x0F;
        module_leds();
        portd_update(0, 0);
        lcd_clear();
        lcd_line(1, "  BOMBA IMHA EDILDI");
        lcd_goto(2, 0); lcd_print("  KALAN SURE ");
        lcd_2d((unsigned char)(time_left / 60)); lcd_char(':'); lcd_2d((unsigned char)(time_left % 60));
        tone_wait(T_K, 12); tone_wait(T_Y, 12); tone_wait(T_M, 12); tone_wait(T_S, 40);
    } else {
        pcf_led_last = 0x55; pcf_write(PCF_LEDS, 0xAA);   // bütün kırmızılar (P0,P2,P4,P6 = 0)
        portd_update(0, 0);
        lcd_clear();
        lcd_line(1, "      B O O M !");
        lcd_line(2, why[0] == 'T' ? "    SURE BITTI" : "   COK FAZLA HATA");
        tone_wait(T_LOW, 150);
    }
    lcd_line(3, "BEYAZ: MENU");
}

void strike(unsigned char m) {
    strikes++;
    uart_print("STRIKE:"); uart_print(mod_name[m]); uart_putc(','); uart_num(strikes); uart_end();
    red_t[m] = 100;                             // 1 sn yanıp sönsün
    tone_on(T_LOW, 40);
    speed = (unsigned char)(4 + strikes);       // her hata saati %25 hızlandırır
    if (strikes >= hak) { end_req = 2; return; }
    ui_strikes = 1;                             // ekranı game_task günceller (yığın derinliği)
}

void solve(unsigned char m) {
    solved |= (unsigned char)(1 << m);
    uart_print("SOLVED:"); uart_print(mod_name[m]); uart_end();
    tone_on(T_S, 15);
    if (solved == 0x0F) end_req = 1;
}

/* ======================= MODÜL: KABLOLAR + POT SUBMIT ======================= */
void wires_task(unsigned char force) {
    unsigned char w, fresh, i;
    if (!wire_flag && !force) return;
    wire_flag = 0;
    w = pcf_read(PCF_WIRES);
    if (state != ST_OYUN) { wires = w; return; }

    // Kablolar: 0 = takılı, 1 = çekilmiş. Yeni çekilenler:
    fresh = (unsigned char)(w & 0x3F & ~cut_mask);
    for (i = 0; i < 6 && !end_req; i++) {
        if (fresh & (1 << i)) {
            cut_mask |= (unsigned char)(1 << i);         // kesildi: geri takmak bir şey değiştirmez
            if (solved & (1 << M_KAB)) continue;
            if (i + 1 == kab) solve(M_KAB); else strike(M_KAB);
        }
    }
    // Pot Onay düğmesi (P6): 1 -> 0 kenarı = basıldı
    if (!end_req && sub_prev && !(w & 0x40) && !pot_wait && !(solved & (1 << M_POT))) {
        uart_print("POT:");
        uart_putc((char)('0' + pot_zone(0))); uart_putc(',');
        uart_putc((char)('0' + pot_zone(1))); uart_putc(',');
        uart_putc((char)('0' + pot_zone(3))); uart_putc(',');
        uart_num(strikes); uart_end();
        pot_wait = 1;
        lcd_line(3, "REHBER ONAYI...");
    }
    sub_prev = (unsigned char)((w >> 6) & 1);
    wires = w;
}

/* ======================= MODÜL: DEVASA DÜĞME ======================= */
unsigned char release_ok(void) {
    unsigned char d[4], i;
    unsigned char m = (unsigned char)(time_left / 60), s = (unsigned char)(time_left % 60);
    d[0] = m / 10; d[1] = m % 10; d[2] = s / 10; d[3] = s % 10;
    if (btn_release == 'D') return d[2] == d[3];
    for (i = 0; i < 4; i++) if (d[i] == (unsigned char)(btn_release - '0')) return 1;
    return 0;
}

void button_task(unsigned char pressed, unsigned char released) {
    unsigned char held, ok;
    if (solved & (1 << M_BTN)) { strip = 0; return; }
    if (pressed & B_ARC) { b_hold = 1; b_t0 = a_down; }   // basma anı kesmeden
    if (b_hold && (btn_now & B_ARC) && (unsigned int)(now() - b_t0) >= 50)
        strip = btn_strip;                      // yarım saniye basılı: şerit bırakma rengine döner
    else if (!b_hold)
        strip = btn_color;                      // basılmamışken: düğmenin rengi
    if ((released & B_ARC) && b_hold) {
        b_hold = 0;
        held = (unsigned char)((unsigned int)(a_up - b_t0) >= 50);
        if (btn_action == 'T') ok = !held;
        else ok = held && release_ok();
        strip = btn_color;
        if (ok) solve(M_BTN); else strike(M_BTN);
    }
}

/* ======================= MODÜL: SIMON ======================= */
void sim_reset_show(unsigned int delay) {       // diziyi baştan göster
    sim_pos = 0; sim_k = 0; sim_on = 0; sim_led = 0;
    sim_next = now() + delay;
}

void simon_color(unsigned char c) {             // tek bir buton bırakıldı
    unsigned char exp, st = strikes > 2 ? 2 : strikes;
    sim_last_in = now();
    exp = sim_map[sim_vowel][st][sim_seq[sim_pos]];
    tone_on(sim_tone[c], 20);
    if (c != exp) { strike(M_SIM); sim_reset_show(150); return; }
    sim_pos++;
    if (sim_pos >= sim_stage) {
        sim_stage++;
        if (sim_stage > sim_len) { sim_led = 0; solve(M_SIM); return; }
        sim_reset_show(80);
    }
}

void simon_task(unsigned char simon_now, unsigned char sp) {
    unsigned int t = now();
    unsigned char c;
    if (solved & (1 << M_SIM)) { sim_led = 0; return; }

    // Girdi: buton BIRAKILINCA sayılır, ve yalnızca tek buton basılmışsa.
    // Böylece 4 butona birden basmak (hile) Simon'u etkilemez.
    sim_gest |= (unsigned char)(sp | simon_now);   // ana döngü kaçırsa bile kesme yakaladı
    if (simon_now) { sim_led = 0; sim_last_in = t; return; }
    if (sim_gest) {
        if (!(sim_gest & (sim_gest - 1))) {
            for (c = 0; !(sim_gest & (1 << c)); c++) continue;
            simon_color(c);
        }
        sim_gest = 0;
        return;
    }
    // Yarım kalan girişte 3 sn beklenirse dizi baştan gösterilir
    if (sim_pos && (unsigned int)(t - sim_last_in) > 300) sim_reset_show(0);
    if (sim_pos) return;                        // giriş sürüyor, gösterme

    // Gösterim: her ışık 0,4 sn yanar, 0,2 sn söner; dizi bitince 2 sn ara
    if ((int)(t - sim_next) < 0) return;
    if (sim_on) {
        sim_on = 0; sim_led = 0; sim_k++;
        sim_next = t + (sim_k >= sim_stage ? 200 : 20);
        if (sim_k >= sim_stage) sim_k = 0;
    } else {
        sim_on = 1;
        sim_led = (unsigned char)(1 << sim_seq[sim_k]);
        tone_on(sim_tone[sim_seq[sim_k]], 25);
        sim_next = t + 40;
    }
}

/* ======================= SERİ MESAJLAR ======================= */
unsigned char num_at(const char *p) {           // "123" -> 123 (en çok 255)
    unsigned char v = 0;
    while (*p >= '0' && *p <= '9') { v = (unsigned char)(v * 10 + (*p - '0')); p++; }
    return v;
}
unsigned char col_idx(char c) {                 // K Y M S -> 0 1 2 3
    return c == 'K' ? 0 : c == 'Y' ? 1 : c == 'M' ? 2 : 3;
}
void start_game_display(void);
void menu_enter(void);

void handle_line(void) {
    char *p;
    unsigned char i;
    line[line_len] = 0;

    if (!strcmp(line, "PING")) { uart_print("PONG"); uart_end(); return; }
    if (!strcmp(line, "ABORT")) {
        speed = 0; solved = 0;
        for (i = 0; i < 4; i++) red_t[i] = 0;
        pcf_led_last = 0x00; module_leds();     // bütün modül LED'lerini söndür
        menu_enter();
        return;
    }
    if (state == ST_BEKLE) {
        if (!strncmp(line, "SN:", 3)) { strncpy(sn, line + 3, 6); sn[6] = 0; got |= 0x01; }
        else if (!strncmp(line, "PIL:", 4)) { bat = num_at(line + 4); got |= 0x02; }
        else if (!strncmp(line, "IND:", 4)) {
            for (i = 0, p = line + 4; *p && i < 15; p++, i++) ind[i] = (*p == ',') ? ' ' : *p;
            ind[i] = 0; got |= 0x04;
        }
        else if (!strncmp(line, "KAB:", 4)) { kab = num_at(line + 4); got |= 0x08; }
        else if (!strncmp(line, "BTN:", 4) && line_len >= 13) {
            // BTN:<renk>,<etiket>,<eylem>,<şerit>,<bırak>   ör. BTN:4,0,H,2,3
            btn_color = (unsigned char)(line[4] - '0') & 7;
            btn_label = (unsigned char)(line[6] - '0') & 3;
            btn_action = line[8];
            btn_strip = (unsigned char)(line[10] - '0') & 7;
            btn_release = line[12];
            got |= 0x10;
        }
        else if (!strncmp(line, "SIM:", 4) && line_len >= 9) {
            sim_vowel = (unsigned char)(line[4] == '1');
            for (i = 0, p = line + 6; *p && i < 5; p++, i++) sim_seq[i] = col_idx(*p);
            sim_len = i; got |= 0x20;
        }
        else if (!strcmp(line, "GO")) {
            if (got == 0x3F && sim_len >= 3 && kab >= 1 && kab <= 6) {
                state = ST_GERI;
            } else if (++resend_n > 3) {
                state = ST_MENU; lcd_clear(); lcd_line(1, "     PI HATA"); __delay_ms(1500); lcd_clear();
            } else {
                got = 0; uart_print("RESEND"); uart_end(); wait_t0 = now();
            }
        }
        return;
    }
    if (state == ST_OYUN && pot_wait && !strncmp(line, "POT:", 4)) {
        pot_wait = 0;
        if (!strcmp(line + 4, "OK")) { show_label(); solve(M_POT); }
        else if (!strcmp(line + 4, "STRIKE")) { show_label(); strike(M_POT); }
        else temp_msg("TEKRAR DENE");
    }
}

void uart_task(void) {
    char c;
    while (rx_tail != rx_head) {
        c = (char)rxb[rx_tail];
        rx_tail = (rx_tail + 1) & 31;
        if (c == '\r') continue;
        if (c == '\n') {
            if (line_len && line_len <= 40) handle_line();   // 41 = taşmış satır: at
            line_len = 0;
        } else if (line_len < 40) {
            line[line_len++] = c;
        } else {
            line_len = 41;                      // çok uzun: satır sonuna kadar at
        }
    }
}

/* ======================= DURUMLAR ======================= */
unsigned int menu_t;
unsigned char menu_redraw = 1, menu_wok = 0xFF;

void menu_enter(void) {
    lcd_clear();
    lcd_line(0, "  KTANE BOMBA IMHA");
    state = ST_MENU; konami_i = 0; cheat = 0;
    strip = 0; sim_led = 0; sim_gest = 0;
    menu_redraw = 1;
    menu_t = now();
}

void menu_task(unsigned char pressed, unsigned char released) {
    unsigned char c, w_ok, z;
    // Konami kodu: Simon butonları bırakıldıkça kontrol
    sim_gest |= (unsigned char)(((pressed | btn_now) >> 1) & 0x0F);
    if (btn_now & B_SIMON) { }                 // hâlâ basılı: bırakılınca sayılır
    else if (sim_gest) {
        if (!(sim_gest & (sim_gest - 1))) {
            for (c = 0; !(sim_gest & (1 << c)); c++) continue;
            tone_on(sim_tone[c], 8);
            if (c == konami[konami_i]) konami_i++;
            else konami_i = (unsigned char)(c == konami[0]);
            if (konami_i > 8) konami_i = 8;
        }
        sim_gest = 0;
    }
    // Ayarlar 200 ms'de bir
    // LCD'ye yalnızca değer DEĞİŞİNCE yaz: LCD yazmak ana döngüyü meşgul eder
    if ((unsigned int)(now() - menu_t) >= 20) {
        menu_t = now();
        c = (unsigned char)(3 + (adc_read(0) >> 7));           // 3..10 dk
        z = (unsigned char)(adc_read(1) / 342);                // 0..2
        if (c != sure_dk || z != zorluk || menu_redraw) {
            sure_dk = c; zorluk = z;
            hak = zorluk == 0 ? 5 : zorluk == 1 ? 3 : 1;
            lcd_goto(1, 0); lcd_print("SURE  : "); lcd_2d(sure_dk); lcd_print(":00 ");
            lcd_goto(2, 0); lcd_print("ZORLUK: "); lcd_print(zor_txt[zorluk]);
        }
        wires_task(1);
        w_ok = (unsigned char)((wires & 0x3F) == 0);
        if (w_ok != menu_wok || menu_redraw) {
            menu_wok = w_ok;
            lcd_line(3, w_ok ? "BEYAZ DUGME: BASLA" : "KABLOLARI TAK!");
        }
        menu_redraw = 0;
    }
    // Başla
    if ((released & B_ARC) && (wires & 0x3F) == 0) {
        cheat = (unsigned char)(konami_i == 8);
        uart_print("START:"); uart_num((unsigned int)sure_dk * 60); uart_putc(','); uart_num(hak); uart_end();
        got = 0; resend_n = 0; sim_len = 0;
        state = ST_BEKLE; wait_t0 = now();
        lcd_line(3, "PI BEKLENIYOR...");
    }
}

void start_game_display(void) {
    unsigned char i;
    // 3-2-1
    lcd_clear();
    for (i = 3; i; i--) {
        lcd_goto(1, 9); lcd_char((char)('0' + i));
        tone_wait(T_S, 10);
        __delay_ms(800);
    }
    // Oyunu kur
    time_left = (unsigned int)sure_dk * 60;
    strikes = 0; solved = 0; cut_mask = 0; pot_wait = 0; msg_on = 0; end_req = 0;
    b_hold = 0; strip = btn_color; cheat_hold = 0;
    sim_stage = 1; sim_gest = 0; sim_reset_show(100);
    for (i = 0; i < 4; i++) red_t[i] = 0;
    pcf_led_last = 0x00; module_leds();
    wires = pcf_read(PCF_WIRES); sub_prev = 1;
    draw_game();
    sec_acc = 0; sec_flag = 0;
    state = ST_OYUN;
    speed = 4;
}

void game_task(unsigned char pressed, unsigned char released) {
    unsigned char simon_now = (unsigned char)((btn_now >> 1) & 0x0F), i;

    // Oyun saniyesi
    if (sec_flag) {
        sec_flag--;
        if (time_left) time_left--;
        uart_print("T:"); uart_num(time_left); uart_putc(','); uart_num(strikes); uart_end();
        show_time();
        if (!tone_ticks) tone_on(T_TICK, 3);
        if (!time_left) { finish(0, "TIME"); return; }
    }
    // Hile: 4 Simon butonu birlikte 2 sn
    if (cheat && simon_now == 0x0F) {
        if (!cheat_hold) { cheat_hold = 1; cheat_t0 = now(); }
        else if ((unsigned int)(now() - cheat_t0) >= 200) { finish(1, ""); return; }
    } else cheat_hold = 0;

    // Pi'den gelen POT kararı da end_req koymuş olabilir
    if (!end_req) wires_task(0);
    if (!end_req) button_task(pressed, released);
    if (!end_req) simon_task(simon_now, (unsigned char)((pressed >> 1) & 0x0F));
    if (end_req) { finish(end_req == 1, "STRIKE"); end_req = 0; return; }
    if (ui_strikes) { ui_strikes = 0; show_strikes(); }

    // Geçici mesaj 2 sn sonra düğme etiketine döner
    if (msg_on && (unsigned int)(now() - msg_t0) >= 200) { msg_on = 0; show_label(); }

    for (i = 0; i < 4; i++) if (red_t[i]) red_t[i]--;
    module_leds();
    portd_update((unsigned char)(sim_led | simon_now), 1);
}

/* =========================== MAIN =========================== */
void main(void) {
    unsigned char last_tick = 0, pressed, released, slow = 0;

    // Portlar (önce PORT, sonra TRIS)
    PORTC = 0x06; TRISC = 0x98;                 // RC1/RC2 buzzer'lar sessiz (aktif LOW)
    ANSEL = 0x0B; ANSELH = 0x00;                // AN0, AN1, AN3 analog; PORTB dijital
    PORTA = 0; TRISA = 0x0B;
    TRISB = 0xFF; OPTION_REGbits.nRBPU = 0; WPUB = 0x3F;
    PORTD = 0; TRISD = 0x00;
    PORTE = 0; TRISE = 0x00;
    CM1CON0 = 0; CM2CON0 = 0;
    ADCON1 = 0x80;

    uart_init();
    i2c_init();
    pcf_write(PCF_WIRES, 0xFF);                 // PCF #1: hepsi giriş
    pcf_write(PCF_LEDS, 0xFF);                  // PCF #2: LED'ler sönük
    lcd_init();

    // Timer1: 10 ms (Fosc/4 = 2 MHz, 1:8 -> 4 us; 2500 tick = 10 ms)
    TMR1H = 0xF6; TMR1L = 0x3C; T1CON = 0x31;
    PIR1bits.TMR1IF = 0; PIE1bits.TMR1IE = 1;
    // RB0/INT: PCF #1 INT (düşen kenar)
    OPTION_REGbits.INTEDG = 0; INTCONbits.INTF = 0; INTCONbits.INTE = 1;
    // UART alma
    PIE1bits.RCIE = 1;
    INTCONbits.PEIE = 1;
    INTCONbits.GIE = 1;                         // EN SON

    uart_print("HELLO:1"); uart_end();
    menu_enter();

    while (1) {
        while (tick == last_tick) continue;     // 10 ms'lik adım
        last_tick = tick;

        // Butonlar: kesmenin yakaladıklarını al ve sıfırla (kısa an kesme kapalı)
        INTCONbits.GIE = 0;
        pressed = k_press; released = k_rel; k_press = 0; k_rel = 0;
        btn_now = k_now; a_down = arc_t_down; a_up = arc_t_up;
        INTCONbits.GIE = 1;

        uart_task();

        switch (state) {
        case ST_MENU:
            menu_task(pressed, released);
            portd_update((unsigned char)((btn_now >> 1) & 0x0F), 1);
            break;
        case ST_BEKLE:
            if ((unsigned int)(now() - wait_t0) > 200) {        // 2 sn cevap yok
                lcd_line(3, "PI BAGLANTISI YOK");
                __delay_ms(1500);
                menu_enter();
            }
            break;
        case ST_GERI:
            start_game_display();
            break;
        case ST_OYUN:
            game_task(pressed, released);
            break;
        case ST_BITTI:
            if (released & B_ARC) { pcf_led_last = 0x00; solved = 0; module_leds(); menu_enter(); }
            break;
        }
        // INT kaçarsa diye kablolar oyunda 250 ms'de bir yine okunur
        if (++slow >= 25) { slow = 0; if (state == ST_OYUN) wire_flag = 1; }
    }
}

/* =========================== ISR =========================== */
void __interrupt() isr(void) {
    unsigned char b, n, k;

    if (PIE1bits.TMR1IE && PIR1bits.TMR1IF) {       // 10 ms
        PIR1bits.TMR1IF = 0;
        TMR1H = 0xF6; TMR1L = 0x3C;
        tick++; t10++;
        // Butonlar: iki ardışık örnek aynıysa kabul; kenarları biriktir
        k = (unsigned char)(~PORTB & 0x3E);
        if (k == k_last && k != k_now) {
            k_press |= (unsigned char)(k & ~k_now);
            k_rel   |= (unsigned char)(k_now & ~k);
            if ((k & ~k_now) & B_ARC) arc_t_down = t10;
            if ((k_now & ~k) & B_ARC) arc_t_up = t10;
            k_now = k;
        }
        k_last = k;
        if (speed) {
            sec_acc += speed;
            if (sec_acc >= 400) { sec_acc -= 400; sec_flag++; }
        }
        if (tone_ticks && --tone_ticks == 0) {
            CCP1CON = 0x00;
            PORTCbits.RC2 = 1;                      // buzzer sessiz (aktif LOW)
        }
    }
    if (INTCONbits.INTE && INTCONbits.INTF) {       // PCF #1 kablo/submit değişti
        INTCONbits.INTF = 0;
        wire_flag = 1;
    }
    if (PIE1bits.RCIE && PIR1bits.RCIF) {           // UART bayt
        while (PIR1bits.RCIF) {
            if (RCSTAbits.OERR) { RCSTAbits.CREN = 0; RCSTAbits.CREN = 1; }
            b = RCREG;
            n = (rx_head + 1) & 31;
            if (n != rx_tail) { rxb[rx_head] = b; rx_head = n; }
        }
    }
}
