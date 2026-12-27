// Trash bot firmware sketch for an ESP32-CAM. NOT YET RUN ON HARDWARE.
//
// WARNING: this cannot detect people yet. rangeAhead() is a placeholder that
// reports "no reading", and with no reading the motors stay off. Do not make it
// return a fixed distance to get the bot moving: write and test the real sensor
// code first, wheels off the ground, with the stop button in hand.
//
// It holds the behaviours the simulator uses, with the same numbers: drive a
// lane, spin the pickup, back off when something jams, stop for people, and hold
// still when the stop button is pressed. Four functions at the bottom are still
// placeholders: distance ahead, heading, reading printed tags and spotting litter.
//
// Pins are examples. The camera uses most of the ESP32-CAM's pins, so the motor
// driver inputs hang off an MCP23017 expander or a second ESP32. Settle that on
// the bench before ordering boards.

#include <Arduino.h>

struct Motor { int fwd, rev, pwm, enc; volatile long ticks; float rate; };
Motor left   = {12, 13, 14, 34, 0, 0};
Motor right  = {15,  2,  4, 35, 0, 0};
Motor pickup = {16, 17,  5, 36, 0, 0};
const int STOP_PIN = 39;                   // pressed = LOW, also cuts motor power in hardware

const float TICKS_PER_REV = 374.0;         // 11 pulses x 34:1 gearbox; check yours
const float WHEEL_R = 0.050, HALF_TRACK = 0.172;   // m
const float CRUISE = 0.40;                 // m/s
const float PICKUP_RPM = 60;
const float ROTOR_STALL_S = 0.25, DRIVE_STALL_S = 0.50, BACK_OFF_S = 0.35;
const float STOP_FOR_PEOPLE_M = 0.60;

void IRAM_ATTR tickL() { left.ticks++; }
void IRAM_ATTR tickR() { right.ticks++; }
void IRAM_ATTR tickP() { pickup.ticks++; }

float rangeAhead();                        // m, from the VL53L0X; NAN if there is no fresh, valid reading
float heading();                           // rad, integrated from the MPU6050
bool  readTag(float &x, float &y, float &yaw);
bool  seeLitter(float &bearing);

void drive(Motor &m, float duty) {         // duty from -1 to 1
  duty = constrain(duty, -1.0f, 1.0f);
  digitalWrite(m.fwd, duty > 0);
  digitalWrite(m.rev, duty < 0);
  analogWrite(m.pwm, int(fabs(duty) * 255));
}

void setRate(Motor &m, float target) {     // rev/s, simple proportional plus feed-forward
  float ff = target / 5.8f;                // 350 rpm no-load at 12 V
  drive(m, ff + 0.25f * (fabs(target) - m.rate) * (target >= 0 ? 1 : -1));
}

void setup() {
  Serial.begin(115200);
  for (Motor *m : {&left, &right, &pickup}) {
    pinMode(m->fwd, OUTPUT); pinMode(m->rev, OUTPUT); pinMode(m->pwm, OUTPUT); pinMode(m->enc, INPUT);
  }
  pinMode(STOP_PIN, INPUT);
  attachInterrupt(left.enc, tickL, RISING);
  attachInterrupt(right.enc, tickR, RISING);
  attachInterrupt(pickup.enc, tickP, RISING);
}

void loop() {
  static uint32_t last = millis();
  static float rotorSlow = 0, driveSlow = 0, backing = 0, laneYaw = 0;
  uint32_t now = millis();
  float dt = (now - last) / 1000.0f;
  if (dt < 0.02f) return;
  last = now;

  for (Motor *m : {&left, &right, &pickup}) {
    noInterrupts(); long n = m->ticks; m->ticks = 0; interrupts();
    m->rate = n / TICKS_PER_REV / dt;
  }

  // Move only on a valid reading that says the way is clear. NAN fails this test, so it stops.
  bool clear = rangeAhead() >= STOP_FOR_PEOPLE_M;
  if (digitalRead(STOP_PIN) == LOW || !clear) {
    drive(left, 0); drive(right, 0); drive(pickup, 0);
    rotorSlow = driveSlow = backing = 0;
    return;
  }

  // Jam recovery, same rule as trashbots/pickup.py.
  float spin = PICKUP_RPM / 60.0f, wheelRate = CRUISE / (2 * PI * WHEEL_R);
  if (backing <= 0) {
    rotorSlow = pickup.rate < 0.2f * spin ? rotorSlow + dt : 0;
    driveSlow = (left.rate + right.rate) / 2 < 0.1f * wheelRate ? driveSlow + dt : 0;
    if (rotorSlow > ROTOR_STALL_S || driveSlow > DRIVE_STALL_S) { backing = BACK_OFF_S; rotorSlow = driveSlow = 0; }
  }
  if (backing > 0) {
    backing -= dt;
    setRate(pickup, -spin / 2); setRate(left, -wheelRate / 2); setRate(right, -wheelRate / 2);
    return;
  }

  float bearing, x, y, yaw;
  float turn = 4.0f * (laneYaw - heading());             // rad/s, hold the lane
  if (seeLitter(bearing)) turn = 3.0f * bearing;         // or go and get something
  if (readTag(x, y, yaw)) { /* correct position, pick the next lane */ }
  float diff = turn * HALF_TRACK / (2 * PI * WHEEL_R);
  setRate(pickup, spin); setRate(left, wheelRate - diff); setRate(right, wheelRate + diff);
}

// ---- To be written and tested on the bench ----
float rangeAhead() { return NAN; }                        // VL53L0X library; return NAN on errors, timeouts and stale data
float heading()    { return 0.0f; }                       // MPU6050 library, calibrate at the station
bool  readTag(float &x, float &y, float &yaw) { return false; }   // github.com/raspiduino/apriltag-esp32
bool  seeLitter(float &bearing) { return false; }         // FOMO model trained in Edge Impulse
