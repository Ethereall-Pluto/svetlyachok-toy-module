// «Світлячок» — макетна версія на Arduino Nano (ATmega328P).
// Та сама логіка, що й у прошивці CH32V003: кнопка -> мелодія + 3 LED -> сон.
// Потрібна, щоб перевірити сценарій гри на макетці або у Wokwi без плати CH32V003.
//
// Підключення (див. документацію, розділ «Прототип на макетці»):
//   D2  <- кнопка на GND (INPUT_PULLUP, INT0 будить зі сну)
//   D3  -> R 470 Ом -> LED1 -> GND
//   D5  -> R 470 Ом -> LED2 -> GND
//   D6  -> R 470 Ом -> LED3 -> GND
//   D9  -> пищалка (пасивна) через 2N7002, або напряму для перевірки в Wokwi

#include <avr/sleep.h>

const uint8_t PIN_BTN = 2;
const uint8_t PIN_LED[3] = {3, 5, 6};   // апаратний ШІМ
const uint8_t PIN_BUZ = 9;

struct Note {
  uint16_t hz;  // 0 = пауза
  uint16_t ms;
};

// Та сама мелодія, що й у svetlyachok.c (CH32V003).
const Note MELODY[] = {
  {1319, 180}, {1568, 180}, {2093, 360},
  {1568, 180}, {1760, 180}, {2093, 360},
  {2637, 500}, {0, 120},    {2093, 600},
};
const uint8_t MELODY_LEN = sizeof(MELODY) / sizeof(MELODY[0]);
const uint8_t DIM = 8;   // «жевріння» неактивних світлячків, 0..255

void ledsWrite(uint8_t a, uint8_t b, uint8_t c) {
  analogWrite(PIN_LED[0], a);
  analogWrite(PIN_LED[1], b);
  analogWrite(PIN_LED[2], c);
}

void playNoteWithLights(const Note &n, uint8_t active) {
  if (n.hz) tone(PIN_BUZ, n.hz); else noTone(PIN_BUZ);
  uint16_t half = n.ms / 2;
  for (uint16_t t = 0; t < n.ms; t += 4) {
    uint16_t pos = (t < half) ? t : (n.ms - t);
    uint8_t peak = (uint32_t)pos * 255 / (half ? half : 1);
    uint8_t l[3] = {DIM, DIM, DIM};
    l[active] = n.hz ? peak : DIM;
    ledsWrite(l[0], l[1], l[2]);
    delay(4);
  }
}

void fadeOutAll(uint16_t ms) {
  for (uint16_t t = 0; t < ms; t += 4) {
    uint8_t lvl = (uint32_t)(ms - t) * 255 / ms;
    ledsWrite(lvl, lvl, lvl);
    delay(4);
  }
  ledsWrite(0, 0, 0);
}

void playShow() {
  for (uint8_t i = 0; i < MELODY_LEN; i++) {
    playNoteWithLights(MELODY[i], i % 3);
  }
  noTone(PIN_BUZ);
  digitalWrite(PIN_BUZ, LOW);
  fadeOutAll(1000);
}

void selfTest() {
  for (uint8_t i = 0; i < 3; i++) {
    digitalWrite(PIN_LED[i], HIGH);
    delay(150);
    digitalWrite(PIN_LED[i], LOW);
  }
  tone(PIN_BUZ, 2093, 120);
  delay(150);
}

void onWake() {}

void sleepUntilButton() {
  attachInterrupt(digitalPinToInterrupt(PIN_BTN), onWake, LOW);  // з power-down будить лише LOW-рівень
  set_sleep_mode(SLEEP_MODE_PWR_DOWN);
  sleep_enable();
  sleep_cpu();
  sleep_disable();
  detachInterrupt(digitalPinToInterrupt(PIN_BTN));
}

bool buttonPressed() {
  return digitalRead(PIN_BTN) == LOW;
}

void setup() {
  pinMode(PIN_BTN, INPUT_PULLUP);
  for (uint8_t i = 0; i < 3; i++) pinMode(PIN_LED[i], OUTPUT);
  pinMode(PIN_BUZ, OUTPUT);
  selfTest();
}

void loop() {
  sleepUntilButton();
  delay(20);                     // антибрязкіт
  if (!buttonPressed()) return;
  playShow();
  while (buttonPressed()) delay(20);
  delay(20);
}
