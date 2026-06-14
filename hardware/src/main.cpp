#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>

static const char* WIFI_SSID = "KAMALESH";
static const char* WIFI_PASSWORD = "kamalesh";

static const char* SERVER_URL = "http://10.164.195.102:8000/mic-level";

const int MIC_PIN = 1;

void connectWiFi() {
  Serial.print("Connecting WiFi");

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi connected");
  Serial.println(WiFi.localIP());
}

void sendMicLevel(int value) {
  if (WiFi.status() == WL_CONNECTED) {
    HTTPClient http;

    http.begin(SERVER_URL);
    http.addHeader("Content-Type", "application/json");

    String body = "{\"mic_level\": " + String(value) + "}";

    int code = http.POST(body);

    Serial.print("Sending mic level: ");
    Serial.println(value);

    Serial.print("Server response code: ");
    Serial.println(code);

    http.end();
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  connectWiFi();
}

void loop() {
  int micValue = analogRead(MIC_PIN);

  sendMicLevel(micValue);

  delay(1000);
}

