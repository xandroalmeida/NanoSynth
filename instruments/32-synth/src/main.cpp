#include <Arduino.h>
#include <MozziConfigValues.h>

#define MOZZI_AUDIO_MODE MOZZI_OUTPUT_INTERNAL_DAC
#define MOZZI_CONTROL_RATE 256

#include <Mozzi.h>
#include <mozzi_midi.h>
#include <mozzi_pgmspace.h>
#include <tables/sin2048_int8.h>

namespace {

constexpr uint8_t kVoiceCount = 10;
constexpr uint8_t kPartialCount = 6;
constexpr uint16_t kStepTicks = MOZZI_CONTROL_RATE / 4;
constexpr uint8_t kSongSteps = 64;
constexpr uint16_t kHammerDecayPerSample = 64;
constexpr uint8_t kSineTableIndexShift = 21;
constexpr uint16_t kReleaseDecayQ15 = 31800;
constexpr uint8_t kSerialBufferSize = 48;
constexpr uint8_t kMaxSerialBytesPerControl = 32;

constexpr uint8_t kHarmonicNumbers[kPartialCount] = {1, 1, 2, 3, 4, 5};
constexpr uint16_t kPartialWeightsQ15[kPartialCount] = {
    21000, 9000, 14500, 9000, 5500, 3200};
constexpr uint16_t kPartialDecayQ15[kPartialCount] = {
    32738, 32732, 32708, 32680, 32645, 32600};

constexpr uint8_t kChordRoots[8] = {48, 45, 41, 43, 48, 41, 50, 48};
constexpr uint8_t kChordThirds[8] = {4, 3, 4, 4, 4, 4, 3, 4};
constexpr uint8_t kMelody[32] = {
    76, 79, 84, 79, 76, 81, 84, 88,
    81, 79, 77, 72, 74, 79, 83, 86,
    88, 86, 84, 79, 81, 84, 81, 77,
    77, 81, 86, 83, 79, 76, 74, 72};

struct PartialState {
  uint32_t phase;
  uint32_t increment;
  uint16_t levelQ15;
  uint16_t decayQ15;
};

struct PianoVoice {
  PartialState partials[kPartialCount];
  uint16_t hammerLevelQ15;
  uint8_t midiNote;
  bool keyHeld;
  bool sustained;
  bool active;
};

PianoVoice voices[kVoiceCount] = {};
uint32_t noiseState = 0x6d2b79f5;
int32_t bodyState = 0;
uint16_t songTick = 0;
uint8_t songStep = 0;
bool demoEnabled = true;
bool sustainEnabled = false;
char serialBuffer[kSerialBufferSize] = {};
uint8_t serialLength = 0;

uint32_t voiceEnergy(const PianoVoice& voice) {
  uint32_t energy = voice.hammerLevelQ15;
  for (uint8_t partial = 0; partial < kPartialCount; ++partial) {
    energy += voice.partials[partial].levelQ15;
  }
  return energy;
}

PianoVoice& selectVoice() {
  for (PianoVoice& voice : voices) {
    if (!voice.active) {
      return voice;
    }
  }

  PianoVoice* quietest = &voices[0];
  uint32_t quietestEnergy = voiceEnergy(*quietest);
  for (uint8_t index = 1; index < kVoiceCount; ++index) {
    const uint32_t energy = voiceEnergy(voices[index]);
    if (energy < quietestEnergy) {
      quietest = &voices[index];
      quietestEnergy = energy;
    }
  }
  return *quietest;
}

float inharmonicityFor(uint8_t midiNote) {
  const float distance = abs(static_cast<int>(midiNote) - 60) / 36.0f;
  return 0.00008f + (0.00045f * distance * distance);
}

uint32_t phaseIncrementFor(float frequencyHz) {
  if (frequencyHz >= (MOZZI_AUDIO_RATE / 2.0f)) {
    return 0;
  }
  return static_cast<uint32_t>(frequencyHz *
                               (4294967296.0f / MOZZI_AUDIO_RATE));
}

void noteOn(uint8_t midiNote, uint8_t velocity, bool keyHeld) {
  PianoVoice& voice = selectVoice();
  const float fundamentalHz = mtof(midiNote);
  const float inharmonicity = inharmonicityFor(midiNote);

  for (uint8_t partial = 0; partial < kPartialCount; ++partial) {
    const float harmonic = kHarmonicNumbers[partial];
    float ratio = harmonic * sqrtf(1.0f +
                                    (inharmonicity * harmonic * harmonic));
    if (partial == 1) {
      ratio *= 1.0015f;
    }

    uint32_t level =
        (static_cast<uint32_t>(kPartialWeightsQ15[partial]) * velocity) / 127;
    if (partial >= 2) {
      level = (level * (80 + (velocity / 3))) / 122;
    }

    int32_t decay = kPartialDecayQ15[partial] +
                    ((60 - static_cast<int32_t>(midiNote)) / 2);
    decay = constrain(decay, 32000, 32760);

    voice.partials[partial] = {
        0,
        phaseIncrementFor(fundamentalHz * ratio),
        static_cast<uint16_t>(level),
        static_cast<uint16_t>(decay)};
  }

  voice.hammerLevelQ15 = 8000 + (static_cast<uint16_t>(velocity) * 120);
  voice.midiNote = midiNote;
  voice.keyHeld = keyHeld;
  voice.sustained = false;
  voice.active = true;
}

void releaseVoice(PianoVoice& voice) {
  voice.keyHeld = false;
  voice.sustained = false;
  for (PartialState& partial : voice.partials) {
    if (partial.decayQ15 > kReleaseDecayQ15) {
      partial.decayQ15 = kReleaseDecayQ15;
    }
  }
}

void noteOff(uint8_t midiNote) {
  for (PianoVoice& voice : voices) {
    if (!voice.active || !voice.keyHeld || voice.midiNote != midiNote) {
      continue;
    }
    voice.keyHeld = false;
    if (sustainEnabled) {
      voice.sustained = true;
    } else {
      releaseVoice(voice);
    }
  }
}

void setSustain(bool enabled) {
  if (sustainEnabled && !enabled) {
    for (PianoVoice& voice : voices) {
      if (voice.active && voice.sustained) {
        releaseVoice(voice);
      }
    }
  }
  sustainEnabled = enabled;
}

void panic() {
  for (PianoVoice& voice : voices) {
    voice = {};
  }
  bodyState = 0;
}

void enterLiveMode() {
  if (demoEnabled) {
    demoEnabled = false;
    panic();
  }
}

void handleCommand(char* command) {
  int note = 0;
  int velocity = 0;
  int enabled = 0;

  if (sscanf(command, "NOTE_ON %d %d", &note, &velocity) == 2) {
    if (note >= 0 && note <= 127 && velocity >= 0 && velocity <= 127) {
      enterLiveMode();
      if (velocity == 0) {
        noteOff(static_cast<uint8_t>(note));
      } else {
        noteOn(static_cast<uint8_t>(note), static_cast<uint8_t>(velocity),
               true);
      }
      return;
    }
  } else if (sscanf(command, "NOTE_OFF %d", &note) == 1) {
    if (note >= 0 && note <= 127) {
      noteOff(static_cast<uint8_t>(note));
      return;
    }
  } else if (sscanf(command, "SUSTAIN %d", &enabled) == 1) {
    if (enabled == 0 || enabled == 1) {
      setSustain(enabled == 1);
      return;
    }
  } else if (strcmp(command, "PANIC") == 0) {
    panic();
    return;
  } else if (strcmp(command, "LIVE") == 0) {
    demoEnabled = false;
    setSustain(false);
    panic();
    Serial.println(F("MODE LIVE"));
    return;
  } else if (strcmp(command, "DEMO") == 0) {
    panic();
    setSustain(false);
    songStep = 0;
    songTick = 0;
    demoEnabled = true;
    Serial.println(F("MODE DEMO"));
    return;
  } else if (strcmp(command, "PING") == 0) {
    Serial.println(F("READY 32-SYNTH 1"));
    return;
  } else if (strcmp(command, "STATUS") == 0) {
    Serial.print(F("STATE "));
    Serial.print(demoEnabled ? F("DEMO ") : F("LIVE "));
    Serial.println(sustainEnabled ? F("SUSTAIN 1") : F("SUSTAIN 0"));
    return;
  }

  Serial.println(F("ERR COMMAND"));
}

void processSerial() {
  uint8_t processed = 0;
  while (Serial.available() > 0 && processed < kMaxSerialBytesPerControl) {
    const char received = static_cast<char>(Serial.read());
    ++processed;
    if (received == '\n') {
      serialBuffer[serialLength] = '\0';
      if (serialLength > 0) {
        handleCommand(serialBuffer);
      }
      serialLength = 0;
    } else if (received != '\r') {
      if (serialLength < kSerialBufferSize - 1) {
        serialBuffer[serialLength++] = received;
      } else {
        serialLength = 0;
        Serial.println(F("ERR OVERFLOW"));
      }
    }
  }
}

void playCurrentStep() {
  const uint8_t measure = songStep / 8;
  const uint8_t position = songStep % 8;
  const uint8_t root = kChordRoots[measure];
  const uint8_t third = kChordThirds[measure];

  uint8_t bassOffset = 7;
  if (position == 0) {
    bassOffset = 0;
  } else if (position == 2 || position == 6) {
    bassOffset = 12;
  } else if (position == 4) {
    bassOffset = third;
  }
  noteOn(root + bassOffset, (position == 0 || position == 4) ? 62 : 50, false);

  if ((position & 1) == 0) {
    const uint8_t melodyVelocity = position == 0 ? 104 : 88;
    noteOn(kMelody[songStep / 2], melodyVelocity, false);
  }

  if (position == 0) {
    noteOn(root + 12 + third, 42, false);
    noteOn(root + 19, 38, false);
  }
}

void updateVoiceEnvelopes() {
  for (PianoVoice& voice : voices) {
    if (!voice.active) {
      continue;
    }

    bool audible = voice.hammerLevelQ15 > 0;
    for (PartialState& partial : voice.partials) {
      partial.levelQ15 = static_cast<uint16_t>(
          (static_cast<uint32_t>(partial.levelQ15) * partial.decayQ15) >> 15);
      if (partial.levelQ15 < 3) {
        partial.levelQ15 = 0;
      } else {
        audible = true;
      }
    }
    voice.active = audible;
  }
}

int8_t nextNoiseSample() {
  noiseState ^= noiseState << 13;
  noiseState ^= noiseState >> 17;
  noiseState ^= noiseState << 5;
  return static_cast<int8_t>(noiseState >> 24);
}

}  // namespace

void setup() {
  Serial.begin(115200);
  startMozzi();
  Serial.println(F("READY 32-SYNTH 1"));
}

void updateControl() {
  processSerial();
  updateVoiceEnvelopes();

  if (demoEnabled && songTick == 0) {
    playCurrentStep();
  }

  if (demoEnabled && ++songTick >= kStepTicks) {
    songTick = 0;
    songStep = (songStep + 1) % kSongSteps;
  }
}

AudioOutput updateAudio() {
  int32_t mix = 0;

  for (PianoVoice& voice : voices) {
    if (!voice.active) {
      continue;
    }

    for (PartialState& partial : voice.partials) {
      if (partial.levelQ15 == 0 || partial.increment == 0) {
        continue;
      }
      partial.phase += partial.increment;
      const uint16_t tableIndex = partial.phase >> kSineTableIndexShift;
      const int8_t sine = FLASH_OR_RAM_READ<const int8_t>(
          SIN2048_DATA + tableIndex);
      mix += (static_cast<int32_t>(sine) * partial.levelQ15) >> 15;
    }

    if (voice.hammerLevelQ15 > 0) {
      mix += (static_cast<int32_t>(nextNoiseSample()) *
              voice.hammerLevelQ15) >> 17;
      voice.hammerLevelQ15 =
          voice.hammerLevelQ15 > kHammerDecayPerSample
              ? voice.hammerLevelQ15 - kHammerDecayPerSample
              : 0;
    }
  }

  bodyState += (mix - bodyState) / 4;
  bodyState = constrain(bodyState, -4095, 4095);
  return MonoOutput::fromNBit(13, bodyState).clip();
}

void loop() {
  audioHook();
}
