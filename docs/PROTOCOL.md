# PIC and Raspberry Pi serial protocol

9600 baud, 8N1, ASCII text, one message per line.

## PIC to Pi

| Message | Meaning |
|---|---|
| `HELLO:1` | PIC powered on |
| `START:<seconds>,<max strikes>` | New game, send a bomb |
| `RESEND` | Bomb data was incomplete, send it again |
| `T:<time left>,<strikes>` | Sent every game second |
| `STRIKE:<module>,<strikes>` | Mistake in a module |
| `SOLVED:<module>` | Module solved |
| `POT:<p1>,<p2>,<p3>,<strikes>` | Potentiometer values, waiting for the Expert |
| `END:WIN,<time left>` / `END:BOOM,TIME` / `END:BOOM,STRIKE` | Game over |
| `PONG` | Answer to `PING` |

Modules: `KAB` (wires), `SIM` (Simon), `POT` (potentiometers), `BTN` (button).

## Pi to PIC

| Message | Meaning |
|---|---|
| `SN:<6 characters>` | Serial number |
| `PIL:<0-4>` | Batteries |
| `IND:<list>` | Indicators, `*` = lit, e.g. `IND:*CAR,FRK` |
| `KAB:<1-6>` | Correct wire |
| `BTN:<colour>,<label>,<action>,<strip>,<release>` | Button data; action is `T` (tap) or `H` (hold) |
| `SIM:<vowel 0/1>,<sequence>` | Simon sequence: `K` red, `Y` green, `M` blue, `S` yellow |
| `GO` | All data sent, start |
| `POT:OK` / `POT:STRIKE` / `POT:RETRY` | The Expert's decision |
| `PING`, `ABORT` | Connection test, cancel the game |
