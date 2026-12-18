# Keep Talking and Nobody Explodes: a physical version

*[Türkçe](README.tr.md)*

A real, hold-in-your-hands version of the video game *Keep Talking and Nobody Explodes*, built with a **PIC16F887** (EasyPIC 5 board) and a **Raspberry Pi 4**.

One player (the **Defuser**) sees the box. The other (the **Expert**) sees only the manual, on a phone or tablet. They have to talk to solve four modules before the timer runs out.

Term project for KOM4670 Microcontrollers and Industrial Applications 2, Yıldız Technical University, Control and Automation Engineering.

![The game box](docs/images/box.jpg)

> The device is a game prop. It contains nothing dangerous.

## How it works

- **PIC16F887, 8 MHz** runs the game in real time: timer, buttons, lights, sound and the LCD.
- **Raspberry Pi 4** creates a random bomb for every game and serves the manual as a web page (Flask) over its own Wi-Fi network.
- The two talk over **UART** (9600 baud) with short text lines. See [docs/PROTOCOL.md](docs/PROTOCOL.md).

| Course topic | Where it is used |
|---|---|
| I2C (100 kHz) | 20x4 LCD and two PCF8574 port expanders |
| UART | PIC and Raspberry Pi link |
| ADC | Three potentiometers |
| PWM | Buzzer tones |
| Interrupts | Pulled wires (RB0/INT), 10 ms Timer1 tick, UART receive |

The pin map is in [docs/HARDWARE.md](docs/HARDWARE.md).

## Modules

| Module | What the Defuser does |
|---|---|
| Wires | Pulls the one correct wire out of six |
| The Button | Taps it, or holds it and releases at the right time |
| Simon Says | Repeats a light sequence with the colours translated by the manual |
| Triple Potentiometer | Sets three knobs to a code; the Expert approves or rejects it |

Every strike speeds up the timer by another 25 %. The LCD text is Turkish; the web manual is in Turkish and English.

## Folders

| Folder | Contents |
|---|---|
| [`firmware/`](firmware) | PIC source (XC8) and prebuilt `.hex` files |
| [`raspberry-pi/`](raspberry-pi) | Flask app, manual page and setup scripts |
| [`enclosure/`](enclosure) | Laser-cut MDF and 3D-printed parts, CadQuery source, wiring list, assembly guide |
| [`docs/`](docs) | Pin map and serial protocol |

## Getting started

**PIC:** create an MPLAB X project for the PIC16F887, add `firmware/ktane_oyun.c` and build it with XC8 at `-O2` (the program uses most of the flash). Or flash `firmware/ktane_oyun.hex`. `ktane_donanim_testi.hex` is a hardware test program.

**Raspberry Pi**, or a PC for testing:

```
pip install flask pyserial
python app.py --port COM6
```

Then open `http://localhost:5000`. The Raspberry Pi setup is described in [raspberry-pi/README.md](raspberry-pi/README.md) (Turkish). The access-point script asks for a Wi-Fi password of your own; none is stored here.

**Enclosure:** 4 mm MDF plus PLA prints. `enclosure/assembly-guide.html` is an interactive 3D assembly and wiring guide (Turkish). Download it and open it in a browser; GitHub does not render it.

## Credits

Made by Buğra Apay.

Inspired by [Keep Talking and Nobody Explodes](https://keeptalkinggame.com/) by Steel Crate Games. The module rules are adapted from the game's bomb defusal manual. This is a student project and is not affiliated with or endorsed by Steel Crate Games.

## License

[MIT](LICENSE), for the code, documentation and enclosure files made for this project. The game's name and its module rules belong to Steel Crate Games and are not covered.
