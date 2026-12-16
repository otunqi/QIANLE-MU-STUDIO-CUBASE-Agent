#pragma once
#include <juce_audio_basics/juce_audio_basics.h>
#include <juce_dsp/juce_dsp.h>
#include <array>
#include <atomic>
#include <vector>
#include "protocol.h"

namespace ma
{
    struct Metrics
    {
        float rmsDb   = -120.0f;
        float peakDb  = -120.0f;
        float crest   = 0.0f;
        float corr    = 0.0f;
        float deessDb = -120.0f;
        std::array<float, kBandCount> bands{};
        bool  valid   = false;
    };

    // 只做分析：实时线程只往里塞样本，后台线程算指标。
    class Analyzer
    {
    public:
        Analyzer();
        void prepare(double sampleRate, int channels);
        void push(const juce::AudioBuffer<float>& buffer);
        Metrics compute();

    private:
        static constexpr int kFftOrder = 11;
        static constexpr int kFftSize = 1 << kFftOrder;

        struct Ring
        {
            explicit Ring(int cap) : buf(cap, 0.0f) {}
            void push(const float* src, int n);
            int ready() const { return static_cast<int>(write - read); }
            void pop(float* dst, int n);

            std::vector<float> buf;
            std::atomic<size_t> write{ 0 }, read{ 0 };
        };

        double sampleRate = 48000.0;
        int    channels   = 2;

        Ring ringL;
        Ring ringR;
        std::vector<float> tmpL;
        std::vector<float> tmpR;

        juce::dsp::FFT fft;
        std::vector<float> fftData;

        Metrics last{};
    };
}
