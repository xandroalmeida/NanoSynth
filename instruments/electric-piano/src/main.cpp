#define MOZZI_CONTROL_RATE 128

#include <MozziConfigValues.h>
#define MOZZI_AUDIO_MODE MOZZI_OUTPUT_2PIN_PWM

#include <Arduino.h>
#include <Mozzi.h>
#include <math.h>
#include <string.h>
#include <tables/sin2048_int8.h>

namespace {

constexpr uint8_t kVoiceCount = 4;
constexpr uint16_t kPhaseTableMask = 2047;
constexpr uint16_t kChorusBufferSize = 192;

struct Voice {
  uint32_t carrierPhase = 0;
  uint32_t modulatorPhase = 0;
  uint32_t carrierIncrement = 0;
  uint32_t modulatorIncrement = 0;
  uint16_t envelope = 0;
  uint8_t note = 0;
  uint8_t velocity = 0;
  bool active = false;
  bool held = false;
};

Voice voices[kVoiceCount];
char serialBuffer[32];
uint8_t serialLength = 0;
int8_t chorusBuffer[kChorusBufferSize] = {};
uint8_t chorusWrite = 0;
uint8_t tremoloPhase = 0;
uint8_t tremoloValue = 255;

uint8_t masterLevel = 205;
uint8_t brightness = 86;
uint16_t decayMs = 4200;
uint16_t releaseMs = 480;
uint8_t tremoloDepth = 22;
uint8_t tremoloRateTenthsHz = 46;
uint8_t chorusMix = 36;

int8_t readSine(uint16_t index) {
  return FLASH_OR_RAM_READ<const int8_t>(SIN2048_DATA + (index & kPhaseTableMask));
}

uint32_t frequencyToIncrement(float frequency) {
  return static_cast<uint32_t>(frequency * (4294967296.0 / MOZZI_AUDIO_RATE));
}

float midiToFrequency(uint8_t note) {
  return 440.0f * powf(2.0f, (static_cast<int16_t>(note) - 69) / 12.0f);
}

uint16_t envelopeStep(uint16_t milliseconds) {
  if (milliseconds == 0) return 65535;
  uint32_t ticks = (static_cast<uint32_t>(milliseconds) * MOZZI_CONTROL_RATE) / 1000UL;
  if (ticks == 0) ticks = 1;
  const uint32_t step = (65535UL + ticks - 1) / ticks;
  return static_cast<uint16_t>(step > 65535UL ? 65535UL : step);
}

Voice &allocateVoice(uint8_t note) {
  for (Voice &voice : voices) {
    if (voice.active && voice.note == note) return voice;
  }
  for (Voice &voice : voices) {
    if (!voice.active) return voice;
  }
  Voice *candidate = &voices[0];
  for (Voice &voice : voices) {
    if ((!voice.held && candidate->held) ||
        (voice.held == candidate->held && voice.envelope < candidate->envelope)) {
      candidate = &voice;
    }
  }
  return *candidate;
}

void noteOn(uint8_t note, uint8_t velocity) {
  note = constrain(note, 24, 108);
  velocity = constrain(velocity, 1, 127);
  Voice &voice = allocateVoice(note);
  const float frequency = midiToFrequency(note);
  voice.carrierPhase = 0;
  voice.modulatorPhase = 0;
  voice.carrierIncrement = frequencyToIncrement(frequency);
  // Uma razão levemente inarmônica produz o ataque metálico característico do tine.
  voice.modulatorIncrement = frequencyToIncrement(frequency * 2.01f);
  voice.envelope = 65535;
  voice.note = note;
  voice.velocity = velocity;
  voice.active = true;
  voice.held = true;
  digitalWrite(LED_BUILTIN, HIGH);
}

void noteOff(uint8_t note) {
  for (Voice &voice : voices) {
    if (voice.active && voice.note == note) voice.held = false;
  }
}

void allNotesOff() {
  for (Voice &voice : voices) {
    voice.active = false;
    voice.held = false;
    voice.envelope = 0;
  }
  digitalWrite(LED_BUILTIN, LOW);
}

void applyCommand(char *command) {
  if (command[0] == '\0' || command[1] != ':') return;
  char *secondValue = strchr(command + 2, ':');
  if (secondValue) *secondValue++ = '\0';
  const long value = atol(command + 2);

  switch (command[0]) {
    case 'N': noteOn(constrain(value, 0, 127), secondValue ? constrain(atol(secondValue), 1, 127) : 100); break;
    case 'F': noteOff(constrain(value, 0, 127)); break;
    case 'V': masterLevel = constrain(value, 0, 255); break;
    case 'B': brightness = constrain(value, 0, 127); break;
    case 'D': decayMs = constrain(value, 500, 10000); break;
    case 'R': releaseMs = constrain(value, 40, 3000); break;
    case 'T': tremoloDepth = constrain(value, 0, 127); break;
    case 'L': tremoloRateTenthsHz = constrain(value, 1, 120); break;
    case 'C': chorusMix = constrain(value, 0, 127); break;
    case '!': allNotesOff(); break;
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
  startMozzi();
}

void updateControl() {
  readSerial();
  bool anyActive = false;
  for (Voice &voice : voices) {
    if (!voice.active) continue;
    anyActive = true;
    const uint16_t step = envelopeStep(voice.held ? decayMs : releaseMs);
    if (voice.envelope <= step) {
      voice.envelope = 0;
      voice.active = false;
      voice.held = false;
    } else {
      voice.envelope -= step;
    }
  }
  if (!anyActive) digitalWrite(LED_BUILTIN, LOW);

  uint16_t phaseStep = (static_cast<uint32_t>(tremoloRateTenthsHz) * 256UL) /
                       (10UL * MOZZI_CONTROL_RATE);
  if (phaseStep == 0) phaseStep = 1;
  tremoloPhase += phaseStep;
  const int8_t sine = readSine(static_cast<uint16_t>(tremoloPhase) << 3);
  tremoloValue = 255 - ((static_cast<uint16_t>(sine + 128) * tremoloDepth) >> 7);
}

AudioOutput updateAudio() {
  int32_t mix = 0;
  for (Voice &voice : voices) {
    if (!voice.active) continue;
    voice.modulatorPhase += voice.modulatorIncrement;
    voice.carrierPhase += voice.carrierIncrement;
    const uint16_t modIndex = (voice.modulatorPhase >> 21) & kPhaseTableMask;
    const int16_t modulator = readSine(modIndex);
    const uint16_t envelope8 = voice.envelope >> 8;
    const int32_t modulation = (static_cast<int32_t>(modulator) * brightness * envelope8) >> 10;
    const uint16_t carrierIndex = ((voice.carrierPhase >> 21) + modulation) & kPhaseTableMask;
    const int16_t sample = readSine(carrierIndex);
    mix += (static_cast<int32_t>(sample) * envelope8 * voice.velocity) >> 15;
  }

  mix = (mix * tremoloValue) >> 8;
  const uint8_t delay = 42 + ((tremoloPhase >> 5) & 0x07);
  const uint8_t readPosition = (chorusWrite + kChorusBufferSize - delay) % kChorusBufferSize;
  const int16_t dry = constrain(mix, -127, 127);
  const int16_t delayed = chorusBuffer[readPosition];
  chorusBuffer[chorusWrite] = dry;
  chorusWrite = (chorusWrite + 1) % kChorusBufferSize;
  const int16_t wet = dry + ((delayed * chorusMix) >> 7);
  const int16_t output = (static_cast<int32_t>(wet) * masterLevel) >> 8;
  return MonoOutput::from8Bit(constrain(output, -128, 127));
}

void loop() {
  audioHook();
}
