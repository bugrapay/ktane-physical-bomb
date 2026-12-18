# Hardware

## PIC16F887 pins

| Pin | Use | Notes |
|---|---|---|
| RA0, RA1, RA3 | Potentiometers 1, 2, 3 | AN0, AN1, AN3 |
| RB0 (INT) | Interrupt from PCF8574 #1 | falling edge |
| RB1 to RB4 | Simon buttons: red, green, blue, yellow | other side to GND, internal pull-ups |
| RB5 | Arcade button | other side to GND, internal pull-up |
| RC2 (CCP1) | Buzzer, PWM | low-level-trigger module: idle HIGH |
| RC3 / RC4 | I2C SCL / SDA | 100 kHz |
| RC6 / RC7 | UART TX / RX | 9600 8N1 |
| RD0 to RD3 | Simon LEDs: red, green, blue, yellow | 470 Ω each |
| RD4 | Arcade button LED | 220 Ω |
| RD5 to RD7 | Button strip LEDs: red, green, blue | 470 Ω each |

`LVP` must be off, otherwise RB3 (Simon blue) does not work as a normal pin.

## I2C devices

| Address | Device | Use |
|---|---|---|
| 0x20 | PCF8574 #1 | P0 to P5: wires 1 to 6 (10 kΩ pull-ups), P6: potentiometer confirm button |
| 0x21 | PCF8574 #2 | Red/green status LED pair for each module, 0 = on |
| 0x27 | 20x4 LCD backpack | Time, strikes, serial number, batteries, indicators |

The 1 kΩ pull-ups on the PCF8574 boards were removed. Only the 4.7 kΩ pull-ups on the LCD backpack remain, because together they would load the bus too heavily.

## Link to the Raspberry Pi

RC6/RC7 go through a GX12 connector (1 = PIC TX, 2 = PIC RX, 3 = GND) to a PL2303 USB-to-TTL cable (5 V), which appears on the Pi as `/dev/ttyUSB0`. Unplug it while programming the PIC.
