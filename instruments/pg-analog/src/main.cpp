#define MOZZI_CONTROL_RATE 128

#include <MozziConfigValues.h>
#define MOZZI_AUDIO_MODE MOZZI_OUTPUT_2PIN_PWM

#include <Arduino.h>
#include <Mozzi.h>
#include <Oscil.h>
#include <StateVariable.h>
#include <tables/saw_analogue512_int8.h>
#include <tables/square_analogue512_int8.h>
#include <tables/triangle512_int8.h>
#include <tables/sin2048_int8.h>
#include <tables/whitenoise8192_int8.h>

namespace {

constexpr uint16_t kMaxFilterHz = 3900;
constexpr uint16_t kChorusBufferSize = 256;

enum EnvelopeStage : uint8_t { IDLE, ATTACK, DECAY, SUSTAIN, RELEASE };

Oscil<512, MOZZI_AUDIO_RATE> dco1(SAW_ANALOGUE512_DATA);
Oscil<512, MOZZI_AUDIO_RATE> dco2(SQUARE_ANALOGUE512_DATA);
Oscil<WHITENOISE8192_NUM_CELLS, MOZZI_AUDIO_RATE> noise(WHITENOISE8192_DATA);
Oscil<2048, MOZZI_CONTROL_RATE> lfo(SIN2048_DATA);
Oscil<2048, MOZZI_CONTROL_RATE> chorusLfo(SIN2048_DATA);
StateVariable<LOWPASS> vcf;

char serialBuffer[24];
uint8_t serialLength = 0;
int8_t chorusBuffer[kChorusBufferSize] = {};
uint8_t chorusWrite = 0;
uint8_t chorusDelay = 42;

uint16_t noteHz = 220;
uint8_t masterLevel = 205;
uint8_t dco1Level = 108;
uint8_t dco2Level = 78;
uint8_t dco1Wave = 0;
uint8_t dco2Wave = 1;
int8_t dco2Octave = 0;
int8_t dco2DetuneCents = 0;
uint8_t crossMod = 0;
uint8_t noiseLevel = 0;

uint16_t cutoffHz = 1700;
uint8_t resonance = 35;
int8_t filterEnv = 70;
uint8_t filterLfo = 12;
uint8_t keyFollow = 40;

uint8_t lfoRateTenthsHz = 38;
uint8_t pitchLfoCents = 5;
uint8_t chorusMix = 42;

uint16_t attackMs = 35;
uint16_t decayMs = 260;
uint8_t sustainLevel = 175;
uint16_t releaseMs = 420;
uint8_t envelopeLevel = 0;
EnvelopeStage envelopeStage = IDLE;
bool gateOpen = false;

const int8_t *waveTable(uint8_t wave) {
  switch (wave) {
    case 1: return SQUARE_ANALOGUE512_DATA;
    case 2: return TRIANGLE512_DATA;
    default: return SAW_ANALOGUE512_DATA;
  }
}

uint8_t envelopeDelta(uint16_t milliseconds, uint8_t distance) {
  if (milliseconds == 0 || distance == 0) return distance;
  const uint32_t ticks = (static_cast<uint32_t>(milliseconds) * MOZZI_CONTROL_RATE) / 1000UL;
  if (ticks == 0) return distance;
  const uint16_t delta = (distance + ticks - 1) / ticks;
  return constrain(delta, 1, 255);
}

void setGate(bool open) {
  if (open == gateOpen) return;
  gateOpen = open;
  envelopeStage = open ? ATTACK : RELEASE;
  digitalWrite(LED_BUILTIN, open ? HIGH : LOW);
}

void updateEnvelope() {
  switch (envelopeStage) {
    case ATTACK: {
      const uint8_t delta = envelopeDelta(attackMs, 255);
      if (attackMs == 0 || envelopeLevel >= 255 - delta) {
        envelopeLevel = 255;
        envelopeStage = DECAY;
      } else {
        envelopeLevel += delta;
      }
      break;
    }
    case DECAY: {
      if (!gateOpen) {
        envelopeStage = RELEASE;
        break;
      }
      const uint8_t delta = envelopeDelta(decayMs, 255 - sustainLevel);
      if (decayMs == 0 || envelopeLevel <= sustainLevel + delta) {
        envelopeLevel = sustainLevel;
        envelopeStage = SUSTAIN;
      } else {
        envelopeLevel -= delta;
      }
      break;
    }
    case SUSTAIN:
      envelopeLevel = sustainLevel;
      if (!gateOpen) envelopeStage = RELEASE;
      break;
    case RELEASE: {
      const uint8_t delta = envelopeDelta(releaseMs, 255);
      if (releaseMs == 0 || envelopeLevel <= delta) {
        envelopeLevel = 0;
        envelopeStage = IDLE;
      } else {
        envelopeLevel -= delta;
      }
      break;
    }
    case IDLE:
      envelopeLevel = 0;
      break;
  }
}

void applyCommand(const char *command) {
  if (command[0] == '\0' || command[1] != ':') return;
  const long value = atol(command + 2);

  switch (command[0]) {
    case 'F': noteHz = constrain(value, 32, 2000); break;
    case 'V': masterLevel = constrain(value, 0, 255); break;
    case 'B': dco1Level = constrain(value, 0, 127); break;
    case 'M': dco2Level = constrain(value, 0, 127); break;
    case '1':
      dco1Wave = constrain(value, 0, 2);
      dco1.setTable(waveTable(dco1Wave));
      break;
    case '2':
      dco2Wave = constrain(value, 0, 2);
      dco2.setTable(waveTable(dco2Wave));
      break;
    case 'D': dco2DetuneCents = constrain(value, -50, 50); break;
    case 'O': dco2Octave = constrain(value, -1, 1); break;
    case 'P': crossMod = constrain(value, 0, 127); break;
    case 'N': noiseLevel = constrain(value, 0, 127); break;
    case 'C': cutoffHz = constrain(value, 80, kMaxFilterHz); break;
    case 'R': resonance = constrain(value, 0, 100); break;
    case 'J': filterEnv = constrain(value, -100, 100); break;
    case 'Y': filterLfo = constrain(value, 0, 100); break;
    case 'K': keyFollow = constrain(value, 0, 100); break;
    case 'L':
      lfoRateTenthsHz = constrain(value, 1, 200);
      lfo.setFreq(lfoRateTenthsHz / 10.0f);
      break;
    case 'X': pitchLfoCents = constrain(value, 0, 100); break;
    case 'S': chorusMix = constrain(value, 0, 127); break;
    case 'A': attackMs = constrain(value, 0, 3000); break;
    case 'E': decayMs = constrain(value, 0, 3000); break;
    case 'H': sustainLevel = constrain(value, 0, 255); break;
    case 'Q': releaseMs = constrain(value, 0, 5000); break;
    case 'G': setGate(value != 0); break;
    case '!':
      setGate(false);
      envelopeLevel = 0;
      envelopeStage = IDLE;
      break;
  }
}

void readSerial() {
  while (Serial.available() > 0) {
    const char incoming = Serial.read();
    if (incoming == '\n' || incoming == '\r') {
      if (serialLength > 0) {
        serialBuffer[serialLength] = '\0';
        applyCommand(serialBuffer);
        serialLength = 0;
      }
    } else if (serialLength < sizeof(serialBuffer) - 1) {
      serialBuffer[serialLength++] = incoming;
    } else {
      serialLength = 0;
    }
  }
}

}  // namespace

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
  lfo.setFreq(lfoRateTenthsHz / 10.0f);
  chorusLfo.setFreq(0.31f);
  noise.setFreq(static_cast<float>(MOZZI_AUDIO_RATE) / WHITENOISE8192_SAMPLERATE);
  vcf.setCentreFreq(cutoffHz);
  vcf.setResonance(190);
  startMozzi();
}

void updateControl() {
  readSerial();
  updateEnvelope();

  const int8_t lfoValue = lfo.next();
  const int16_t pitchMod = (static_cast<int32_t>(noteHz) * lfoValue * pitchLfoCents) / 152400L;
  const uint16_t dco1Hz = constrain(static_cast<int32_t>(noteHz) + pitchMod, 20, 4000);

  int32_t dco2Hz = noteHz;
  if (dco2Octave < 0) dco2Hz >>= 1;
  if (dco2Octave > 0) dco2Hz <<= 1;
  dco2Hz += (dco2Hz * dco2DetuneCents) / 1200L;
  dco2Hz += pitchMod;
  dco1.setFreq(static_cast<int>(dco1Hz));
  dco2.setFreq(static_cast<int>(constrain(dco2Hz, 20, 4000)));

  const int32_t envBipolar = envelopeLevel;
  const int32_t envOffset = (envBipolar * filterEnv * 12L) / 10L;
  const int32_t lfoOffset = (static_cast<int32_t>(lfoValue) * filterLfo * 8L) / 10L;
  const int32_t keyOffset = (static_cast<int32_t>(noteHz) - 220L) * keyFollow / 100L;
  vcf.setCentreFreq(constrain(static_cast<int32_t>(cutoffHz) + envOffset + lfoOffset + keyOffset,
                              40L, static_cast<long>(kMaxFilterHz)));
  // StateVariable usa valores menores para mais ressonancia.
  vcf.setResonance(constrain(245 - (resonance * 2), 35, 245));

  const int8_t chorusMotion = chorusLfo.next();
  chorusDelay = 46 + ((static_cast<int16_t>(chorusMotion) * 10) >> 7);
}

AudioOutput updateAudio() {
  const int16_t dco2Sample = dco2.next();
  const int16_t dco1Sample = dco1.phMod(static_cast<int32_t>(dco2Sample) * crossMod * 3);
  int16_t mixed = ((dco1Sample * dco1Level) >> 7) + ((dco2Sample * dco2Level) >> 7);
  mixed += (noise.next() * noiseLevel) >> 7;

  const int16_t filtered = constrain(vcf.next(mixed), -255, 255);
  const int16_t shaped = (filtered * envelopeLevel) >> 8;

  const uint8_t readPosition = chorusWrite - chorusDelay;
  const int16_t delayed = chorusBuffer[readPosition];
  chorusBuffer[chorusWrite++] = constrain(shaped, -128, 127);
  const int16_t chorused = shaped + ((delayed * chorusMix) >> 7);
  const int16_t output = (static_cast<int32_t>(chorused) * masterLevel) >> 9;
  return MonoOutput::from8Bit(constrain(output, -128, 127));
}

void loop() {
  audioHook();
}
