#pragma once
#include <juce_audio_basics/juce_audio_basics.h>
#include <juce_dsp/juce_dsp.h>
#include <array>
#include <atomic>
#include <deque>
#include <vector>
#include "protocol.h"

namespace ma
{
    // 一帧分析结果。dB 全部为 dBFS。
    // 频段按功率占比分配，所以不会出现超过整轨 RMS 的假值。
    struct Metrics
    {
        // ---- level / dynamics ----
        float rmsDb      = -120.0f;
        float peakDb     = -120.0f;
        float truePeakDb = -120.0f;
        float crest      = 0.0f;
        float plr        = 0.0f;
        float lufsM      = -120.0f;
        float lufsS      = -120.0f;
        float lufsI      = -120.0f;
        float lra        = 0.0f;
        float transients = 0.0f;
        int   clips      = 0;
        int   clipRuns   = 0;
        float dcOffset   = 0.0f;
        float noiseFloorDb = -120.0f;
        float attackMs   = 0.0f;
        float decayMs    = 0.0f;

        // ---- spectrum ----
        std::array<float, kBandCount>   bands{};
        std::array<float, kCurvePoints> curve{};
        float lowPct  = 0.0f;
        float midPct  = 0.0f;
        float highPct = 0.0f;
        float deessDb = -120.0f;

        // ---- timbre ----
        float centroid = 0.0f;
        float tilt     = 0.0f;
        float flatness = 0.0f;

        // ---- stereo ----
        float corr     = 0.0f;
        float width    = 0.0f;
        float monoLoss = 0.0f;

        // ---- pitch / voice ----
        float f0           = 0.0f;
        float centsDev     = 0.0f;   // deviation from nearest semitone, +/- 50
        float noteNumber   = 0.0f;   // MIDI note (float)
        float vibratoRate  = 0.0f;   // Hz
        float vibratoDepth = 0.0f;   // cents
        float formant1     = 0.0f;   // Hz
        float formant2     = 0.0f;
        float formant3     = 0.0f;
        float breathiness  = 0.0f;   // 0..1
        float hnr          = 0.0f;   // dB

        // ---- space / quality ----
        float drr      = 0.0f;       // direct-to-reverb indicator 0..1
        bool  plosive  = false;
        bool  sibilant = false;
        bool  inverted = false;
        bool  clipped  = false;

        bool valid = false;
    };

    class Analyzer
    {
    public:
        Analyzer();
        void prepare(double sampleRate, int channels);
        void push(const juce::AudioBuffer<float>& buffer);
        Metrics compute();

        // ---- history for the editor ----
        void getSpectrogram(std::vector<std::array<float, kBandCount>>& out);
        void getPitchHistory(std::vector<float>& out);      // cents deviation
        void getLevelHistory(std::vector<float>& out);      // rms dB
        void getEnvelope(std::vector<float>& out);          // 500 Hz downsampled

        // ---- reference A/B ----
        void takeReference();
        Metrics referenceMetrics() const { return reference; }
        bool    hasReference() const { return refValid; }

        void resetIntegrated();

    private:
        static constexpr int kFftOrder = 13;
        static constexpr int kFftSize  = 1 << kFftOrder;

        // pitch analysis runs on a 4x downsampled signal (12 kHz)
        static constexpr int kDsFactor = 4;
        static constexpr int kDsSize   = kFftSize / kDsFactor;   // 2048

        struct Ring
        {
            explicit Ring(int cap) : buf((size_t) cap, 0.0f) {}
            void push(const float* src, int n);
            void pop(float* dst, int n);
            int  ready() const { return (int) (write.load() - read.load()); }

            std::vector<float> buf;
            std::atomic<size_t> write{ 0 }, read{ 0 };
        };

        double sampleRate = 48000.0;
        int    channels   = 2;

        Ring ringL, ringR;

        std::vector<float> tmpL, tmpR, tmpM, window;
        std::vector<float> fftData;
        std::vector<float> ds;      // downsampled
        std::vector<float> env;     // per-frame envelope @500 Hz

        juce::dsp::FFT fft;

        // K-weighting
        juce::dsp::IIR::Filter<float> kShelf, kHighPass;
        juce::dsp::IIR::Coefficients<float>::Ptr kShelfCoefs, kHighPassCoefs;
        std::atomic<double> kSumSq{ 0.0 };
        std::atomic<long long> kCount{ 0 };
        double lufsSmoothed = 0.0;

        // integrated loudness histogram, 1 LU bins from -70..0
        std::array<long, 100> loudHist{};
        double integratedPower = 0.0;
        long   integratedCount = 0;

        // trackers
        float prevFrameRms = 0.0f;
        float prevLowDb = -120.0f;
        float noiseFloor = -120.0f;
        std::deque<double> attackTimes;
        std::deque<float>  f0History;     // recent f0 values
        std::deque<float>  centsHistory;  // recent cents deviations

        // long-term display history
        std::deque<std::array<float, kBandCount>> spectro;
        std::deque<float> levelHist;
        std::deque<float> envelopeHist;

        Metrics last;
        Metrics reference;
        bool refValid = false;

        juce::CriticalSection histLock;

        void buildKWeighting();
        void analysePitch(double& f0, double& rPeriodic, double& rReverb);
        void analyseFormants(const std::array<float, kCurvePoints>& curve,
                             Metrics& m);
        void updateLoudnessHistogram(float lufsM);
    };
}