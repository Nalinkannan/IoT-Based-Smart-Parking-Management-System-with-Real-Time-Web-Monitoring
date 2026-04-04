# Smart Parking System 🚗

A small Arduino project that tracks available parking slots in real time and shows it on a live web dashboard.

## What it does

There are IR sensors at the entry and exit of the parking area. When a car passes through, the Arduino updates the slot count and controls a servo gate + LEDs accordingly. A Python server reads this over serial (COM5) and streams the data to a web dashboard — no page refresh needed.

## Hardware used

- Arduino Uno
- 2× IR sensors (entry & exit)
- Servo motor (gate)
- I2C LCD (16×2)
- BreadBoard
- Traffic Light LED 5V
- Jumper wires

## How to run

1. Upload the Arduino code and keep it connected on COM5
2. Install dependencies:
   ```
   pip install flask pyserial
   ```
3. Run the server:
   ```
   python server.py
   ```
4. Open `http://localhost:5000` in your browser

## How to host in the internet

To share it publicly, install ngrok and setup it.

run `ngrok http 5000` in a second terminal and use the link it gives you.

## Project structure

```
├── arduino_code.ino        → main Arduino sketch
├── server.py       → Flask backend, reads serial data
└── dashboard.html  → live web dashboard (served by Flask)
```

## Notes

The web dashboard connects over SSE (Server-Sent Events) so updates are instant. If the Arduino disconnects, the server automatically retries every 3 seconds and the dashboard shows an offline indicator.

Built for Basic Multidisciplinary Project course at VIT Vellore.
