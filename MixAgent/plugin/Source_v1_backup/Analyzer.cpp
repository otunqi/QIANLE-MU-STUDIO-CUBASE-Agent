#include "Analyzer.h"

namespace ma
{
    static float toDb(float v)
    {
        if (v < 1e-12f) return -120.0f;
        return juce::Decibels::gainToDecibels(v, -120.0f);
    }

    void Analyzer::Ring::push(const float* src, int n)
    {
        for (int i = 0; i < n; ++i)
            buf[write.fetch_add(1) % buf.size()] = src[i];
    }

    void Analyzer::Ring::pop(float* dst, int n)
    {
        for (int i = 0; i < n; ++i)
            dst[i] = buf[read.fetch_add(1) % buf.size()];
    }

    Analyzer::Analyzer()
        : ringL(kFftSize * 2),
          ringR(kFftSize * 2),
          fft(kFftOrder)
    {
        tmpL.resize(kFftSize);
        tmpR.resize(kFftSize);
        fftData.resize(kFftSize * 2, 0.0f);
    }

    void Analyzer::prepare(double sr, int ch)
    {
        sampleRate = sr;
        channels   = juce::jlimit(1, 2, ch);
        last = Metrics{};
    }

    void Analyzer::push(const juce::AudioBuffer<float>& buffer)
    {
        const int n = buffer.getNumSamples();
        if (n <= 0) return;

        const float* L = buffer.getReadPointer(0);
        const float* R = buffer.getNumChannels() > 1 ? buffer.getReadPointer(1) : L;

        ringL.push(L, n);
        ringR.push(R, n);
    }

    Metrics Analyzer::compute()
    {
        int avail = juce::jmin(ringL.ready(), ringR.ready());
        if (avail < kFftSize)
            return last;

        ringL.pop(tmpL.data(), kFftSize);
        ringR.pop(tmpR.data(), kFftSize);

        // 时域统计
        double sumL2 = 0.0, sumR2 = 0.0, sumLR = 0.0, peak = 0.0;
        for (int i = 0; i < kFftSize; ++i)
        {
            const float l = tmpL[i], r = tmpR[i];
            sumL2 += (double) l * l;
            sumR2 += (double) r * r;
            sumLR += (double) l * r;
            const double al = std::fabs(l), ar = std::fabs(r);
            if (al > peak) peak = al;
            if (ar > peak) peak = ar;
        }

        const double meanL2 = sumL2 / kFftSize;
        const double meanR2 = sumR2 / kFftSize;
        const double rms    = std::sqrt((meanL2 + meanR2) * 0.5);
        const double denom  = std::sqrt(meanL2 * meanR2);
        const double corr   = denom > 1e-12 ? sumLR / kFftSize / denom : 0.0;

        // 汉宁窗 + 频率谱（只算非负频率，输出幅度）
        for (int i = 0; i < kFftSize; ++i)
        {
            const float w = 0.5f * (1.0f - std::cos(2.0f * (float) juce::MathConstants<float>::pi * i / (kFftSize - 1)));
            fftData[i] = 0.5f * (tmpL[i] + tmpR[i]) * w;
        }
        for (int i = kFftSize; i < kFftSize * 2; ++i)
            fftData[i] = 0.0f;
        fft.performFrequencyOnlyForwardTransform(fftData.data(), true);

        const double binHz = sampleRate / kFftSize;
        auto bandEnergy = [&](float lo, float hi)
        {
            const int k0 = juce::jmax(1, (int) std::ceil(lo / binHz));
            const int k1 = juce::jmin(kFftSize / 2, (int) std::floor(hi / binHz));
            double e = 0.0;
            for (int k = k0; k <= k1; ++k)
            {
                const double mag = fftData[k];
                e += mag * mag;
            }
            return e / juce::jmax(1, k1 - k0 + 1);
        };

        Metrics m;
        m.rmsDb   = toDb((float) rms);
        m.peakDb  = toDb((float) peak);
        m.crest   = rms > 1e-12f ? (float) (peak / rms) : 0.0f;
        m.corr    = (float) juce::jlimit(-1.0, 1.0, corr);
        m.valid   = true;

        for (int i = 0; i < kBandCount; ++i)
            m.bands[i] = toDb((float) bandEnergy(kBands[i].lo, kBands[i].hi));

        m.deessDb = toDb((float) bandEnergy(6000.0f, 10000.0f));

        last = m;
        return m;
    }
}
