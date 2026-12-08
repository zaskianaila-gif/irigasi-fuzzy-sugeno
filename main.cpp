#include <Arduino.h>
/*
  Irigasi Otomatis - Fuzzy Sugeno + IoT (ESP32)
  Sensor : soil moisture kapasitif (GPIO34), DHT22 (GPIO4)
  Aktuator: relay -> pompa air (GPIO26)
  IoT     : ThingSpeak (HTTP)
  Library : "DHT sensor library" + "Adafruit Unified Sensor" (Library Manager)
*/
#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>

// ====== ISI SESUAI KEBUTUHAN ======
const char* WIFI_SSID = "NAMA_WIFI";
const char* WIFI_PASS = "PASSWORD_WIFI";
const char* TS_API_KEY = "WRITE_API_KEY_THINGSPEAK";

#define PIN_SOIL   34
#define PIN_DHT     4
#define PIN_RELAY  26
#define RELAY_ON  LOW      // ubah ke HIGH jika modul relay aktif-HIGH
#define RELAY_OFF HIGH

// Kalibrasi sensor (WAJIB diukur sendiri): nilai ADC saat sensor di udara (kering) dan di air (basah)
const int ADC_KERING = 3200;
const int ADC_BASAH  = 1400;

const unsigned long INTERVAL_KONTROL = 10UL * 60UL * 1000UL;  // jeda antar penyiraman (10 menit)
const unsigned long INTERVAL_KIRIM   = 20UL * 1000UL;         // kirim data IoT (ThingSpeak min. 15 detik)
const float DURASI_MAKS = 40.0;                               // batas pengaman pompa (detik)

DHT dht(PIN_DHT, DHT22);
unsigned long tKontrol = 0, tKirim = 0;
float durasiTerakhir = 0;
bool pompaOn = false;

// ---------- fungsi keanggotaan ----------
float trap(float x, float a, float b, float c, float d) {
  float kiri  = (b > a) ? (x - a) / (b - a) : 1.0;
  float kanan = (d > c) ? (d - x) / (d - c) : 1.0;
  return constrain(min(kiri, kanan), 0.0, 1.0);
}
float tri(float x, float a, float b, float c) { return trap(x, a, b, b, c); }

// ---------- Fuzzy Sugeno orde nol ----------
float fuzzySugeno(float k, float t) {
  float mk[3] = { trap(k, 0, 0, 30, 50), tri(k, 30, 50, 70), trap(k, 50, 70, 100, 100) };  // Kering, Lembab, Basah
  float ms[3] = { trap(t, 0, 0, 22, 28), tri(t, 22, 28, 34), trap(t, 28, 34, 40, 40) };    // Dingin, Normal, Panas
  const float Z[3][3] = { {20, 30, 40},    // Kering
                          { 0, 10, 20},    // Lembab
                          { 0,  0,  0} };  // Basah
  float sumA = 0, sumAZ = 0;
  for (int i = 0; i < 3; i++)
    for (int j = 0; j < 3; j++) {
      float a = min(mk[i], ms[j]);
      sumA += a;
      sumAZ += a * Z[i][j];
    }
  return (sumA > 0) ? sumAZ / sumA : 0;
}

float bacaKelembaban() {
  long total = 0;
  for (int i = 0; i < 20; i++) { total += analogRead(PIN_SOIL); delay(5); }
  float adc = total / 20.0;
  float persen = (ADC_KERING - adc) * 100.0 / (ADC_KERING - ADC_BASAH);
  return constrain(persen, 0.0, 100.0);
}

void sambungWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long mulai = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - mulai < 10000) delay(250);
}

void kirimThingSpeak(float k, float t, float z) {
  sambungWiFi();
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  String url = String("http://api.thingspeak.com/update?api_key=") + TS_API_KEY +
               "&field1=" + String(k, 1) + "&field2=" + String(t, 1) +
               "&field3=" + String(z, 1) + "&field4=" + String(pompaOn ? 1 : 0);
  http.begin(url);
  http.GET();
  http.end();
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, RELAY_OFF);
  analogReadResolution(12);
  dht.begin();
  sambungWiFi();
  tKontrol = millis() - INTERVAL_KONTROL;   // langsung evaluasi saat pertama menyala
}

void loop() {
  unsigned long now = millis();
  float k = bacaKelembaban();
  float t = dht.readTemperature();

  if (!isnan(t) && now - tKontrol >= INTERVAL_KONTROL) {
    tKontrol = now;
    float z = min(fuzzySugeno(k, t), DURASI_MAKS);
    durasiTerakhir = z;
    Serial.printf("Tanah=%.1f%%  Suhu=%.1fC  -> Pompa %.1f detik\n", k, t, z);
    if (z >= 1.0) {
      pompaOn = true;
      digitalWrite(PIN_RELAY, RELAY_ON);
      kirimThingSpeak(k, t, z);            // laporkan saat pompa menyala
      delay((unsigned long)(z * 1000));    // pompa menyala selama z detik
      digitalWrite(PIN_RELAY, RELAY_OFF);
      pompaOn = false;
    }
  }

  if (!isnan(t) && now - tKirim >= INTERVAL_KIRIM) {
    tKirim = millis();
    kirimThingSpeak(k, t, durasiTerakhir);
  }
  delay(500);
}
