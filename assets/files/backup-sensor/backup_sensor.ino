#include <SPI.h>
#include <TFT_eSPI.h>

// -------------------- PIN SETUP --------------------
#define TRIG_LEFT    25
#define TRIG_CENTER  26
#define TRIG_RIGHT   27

#define ECHO_SHARED  13   // ONLY ONE ECHO PIN (shared)

// -------------------- DISPLAY SETUP --------------------
TFT_eSPI tft = TFT_eSPI();
String lastStr = "";

// Font numbers depend on TFT_eSPI settings; if font 8 gives trouble, change bigFont to 7 or 6.
int bigFont  = 8;   // large numeric font
int unitFont = 4;   // CM font

const int MAX_DISPLAY_DIST = 100; // cm for bar mapping

// -------------------- TIMING --------------------
const uint32_t ECHO_TIMEOUT_US    = 30000; // 30ms
const uint16_t BETWEEN_SENSORS_MS = 50;    // quiet time to avoid cross-talk

// -------------------- UI HELPERS --------------------
int getFontHeight(int fontNum) {
  tft.setTextFont(fontNum);
  return tft.fontHeight(fontNum);
}

void drawNoSignal() {
  // Draw a "no reading" screen so TFT doesn't look dead
  tft.fillScreen(TFT_WHITE);

  tft.setTextColor(TFT_BLACK, TFT_WHITE);

  // Big dashes centered
  String msg = "---";
  tft.setTextFont(bigFont);
  int w = tft.textWidth(msg, bigFont);
  int h = getFontHeight(bigFont);
  int x = (tft.width() - w) / 2;
  int y = (tft.height() - h) / 2 - 10;

  tft.setCursor(x, y, bigFont);
  tft.println(msg);

  // Grey bar at bottom
  int barHeight = 30;
  int barY = tft.height() - barHeight - 4;
  tft.fillRect(0, barY, tft.width(), barHeight, TFT_DARKGREY);

  lastStr = "NOSIG";
}

void drawDistance(int value) {
  String numStr = String(value);
  String unitStr = "CM";

  uint16_t accentColor;
  if (value <= 20)      accentColor = TFT_RED;
  else if (value <= 50) accentColor = TFT_YELLOW;
  else                  accentColor = TFT_GREEN;

  int hNum  = getFontHeight(bigFont);
  int hUnit = getFontHeight(unitFont);
  int totalHeight = hNum + hUnit + 5;

  int startY = (tft.height() - totalHeight) / 2;
  tft.fillRect(0, startY, tft.width(), totalHeight, TFT_WHITE);

  tft.setTextFont(bigFont);
  int numWidth = tft.textWidth(numStr, bigFont);
  int xNum = (tft.width() - numWidth) / 2;

  tft.setTextColor(accentColor, TFT_WHITE);
  tft.setCursor(xNum, startY, bigFont);
  tft.println(numStr);

  tft.setTextFont(unitFont);
  int unitWidth = tft.textWidth(unitStr, unitFont);
  int xUnit = (tft.width() - unitWidth) / 2;
  int yUnit = startY + hNum + 5;

  if (value > 20) {
    tft.setTextColor(TFT_BLACK, TFT_WHITE);
    tft.setCursor(xUnit, yUnit, unitFont);
    tft.println(unitStr);
  } else {
    tft.fillRect(0, yUnit, tft.width(), hUnit, TFT_WHITE);
  }

  // Bar
  int barHeight = 30;
  int barY = tft.height() - barHeight - 4;

  int d = value;
  if (d < 0) d = 0;
  if (d > MAX_DISPLAY_DIST) d = MAX_DISPLAY_DIST;

  float p = 1.0f - (d / (float)MAX_DISPLAY_DIST);
  if (p < 0) p = 0;
  if (p > 1) p = 1;

  int filledWidth = (int)(tft.width() * p);

  tft.fillRect(0, barY, tft.width(), barHeight, TFT_DARKGREY);
  tft.fillRect(0, barY, filledWidth, barHeight, accentColor);

  // STOP warning
  int warnFont = 2;
  int warnHeight = getFontHeight(warnFont);
  int warnY = barY - warnHeight - 2;

  tft.fillRect(0, warnY, tft.width(), warnHeight, TFT_WHITE);

  if (value <= 20) {
    String warn = "STOP";
    tft.setTextFont(warnFont);
    int warnWidth = tft.textWidth(warn, warnFont);
    int warnX = (tft.width() - warnWidth) / 2;

    tft.setTextColor(TFT_RED, TFT_WHITE);
    tft.setCursor(warnX, warnY, warnFont);
    tft.println(warn);
  }
}

// -------------------- SENSOR --------------------
long readEchoUs(int trigPin) {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);

  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  return pulseIn(ECHO_SHARED, HIGH, ECHO_TIMEOUT_US);
}

int usToRoundedCm(long echoUs) {
  if (echoUs <= 0) return 9999;

  float dist = echoUs * 0.0343f / 2.0f; // cm
  int rounded = (int)(dist / 5.0f + 0.5f) * 5;
  if (rounded < 0) rounded = 0;
  return rounded;
}

void setup() {
  Serial.begin(115200);

  pinMode(TRIG_LEFT, OUTPUT);
  pinMode(TRIG_CENTER, OUTPUT);
  pinMode(TRIG_RIGHT, OUTPUT);

  pinMode(ECHO_SHARED, INPUT);

  digitalWrite(TRIG_LEFT, LOW);
  digitalWrite(TRIG_CENTER, LOW);
  digitalWrite(TRIG_RIGHT, LOW);

  tft.init();
  tft.setRotation(0);          // try 0/1/2/3 if orientation is weird
  tft.fillScreen(TFT_BLACK);   // quick "alive" flash
  delay(150);
  drawNoSignal();              // show something even before sensors work
}

void loop() {
  long usL = readEchoUs(TRIG_LEFT);
  delay(BETWEEN_SENSORS_MS);

  long usC = readEchoUs(TRIG_CENTER);
  delay(BETWEEN_SENSORS_MS);

  long usR = readEchoUs(TRIG_RIGHT);
  delay(BETWEEN_SENSORS_MS);

  int cmL = usToRoundedCm(usL);
  int cmC = usToRoundedCm(usC);
  int cmR = usToRoundedCm(usR);

  // If all timed out, SHOW "NO SIGNAL" (don’t silently return forever)
  if (cmL == 9999 && cmC == 9999 && cmR == 9999) {
    if (lastStr != "NOSIG") drawNoSignal();

    Serial.println("L: --  C: --  R: --  => no signal");
    delay(100);
    return;
  }

  int closest = cmL;
  if (cmC < closest) closest = cmC;
  if (cmR < closest) closest = cmR;

  String currentStr = String(closest);
  if (currentStr != lastStr) {
    drawDistance(closest);
    lastStr = currentStr;
  }

  Serial.print("L: "); Serial.print(cmL);
  Serial.print("  C: "); Serial.print(cmC);
  Serial.print("  R: "); Serial.print(cmR);
  Serial.print("  => closest: "); Serial.print(closest);
  Serial.println(" CM");

  delay(50);
}
