#include "Analyzer.h"

namespace ma
{
    static float toDb(float v)
    {
        if (!(v > 1e-7f)) return -120.0f;
        return juce::Decibels::gainToDecibels(v, -120.0f);
    }

    void Analyzer::Ring::push(const float* src, int n)
    {
        size_t w = write.load();
        for (int i = 0; i < n; ++i)
            buf[(w + (size_t) i) % buf.size()] = src[i];
        write.store(w + (size_t) n);
    }

    void Analyzer::Ring::pop(float* dst, int n)
    {
        size_t r = read.load();
        for (int i = 0; i < n; ++i)
            dst[i] = buf[(r + (size_t) i) % buf.size()];
        read.store(r + (size_t) n);
    }

    Analyzer::Analyzer()
        : ringL(kFftSize * 4),
          ringR(kFftSize * 4),
          fft(kFftOrder)
    {
        tmpL.resize(kFftSize);
        tmpR.resize(kFftSize);
        tmpM.resize(kFftSize);
        window.resize(kFftSize);
        fftData.resize(kFftSize * 2, 0.0f);
        ds.resize(kDsSize, 0.0f);
        env.resize(128, 0.0f);

        for (int i = 0; i < kFftSize; ++i)
        {
            const float x = (float) i / (float) (kFftSize - 1);
            window[(size_t) i] = 0.5f - 0.5f * std::cos(2.0f * juce::MathConstants<float>::pi * x);
        }
    }

    void Analyzer::buildKWeighting()
    {
        kShelfCoefs = juce::dsp::IIR::Coefficients<float>::makeHighShelf(
            sampleRate, 1681.974450955533, 0.7071752369554196,
            juce::Decibels::decibelsToGain(3.999843853973347));

        kHighPassCoefs = juce::dsp::IIR::Coefficients<float>::makeHighPass(
            sampleRate, 38.13547087602444, 0.5003270373238773);

        juce::dsp::ProcessSpec spec{ sampleRate, 512, 1 };
        kShelf.prepare(spec);
        kHighPass.prepare(spec);
        kShelf.coefficients = kShelfCoefs;
        kHighPass.coefficients = kHighPassCoefs;
    }

    void Analyzer::prepare(double sr, int ch)
    {
        sampleRate = sr > 0 ? sr : 48000.0;
        channels   = juce::jlimit(1, 2, ch);
        buildKWeighting();

        kSumSq.store(0.0);
        kCount.store(0);
        lufsSmoothed = 0.0;
        prevFrameRms = 0.0f;
        prevLowDb = -120.0f;
        noiseFloor = -120.0f;
        attackTimes.clear();
        f0History.clear();
        centsHistory.clear();
        resetIntegrated();

        juce::ScopedLock sl(histLock);
        spectro.clear();
        levelHist.clear();
        envelopeHist.clear();

        last = Metrics{};
    }

    void Analyzer::resetIntegrated()
    {
        loudHist.fill(0);
        integratedPower = 0.0;
        integratedCount = 0;
    }

    void Analyzer::push(const juce::AudioBuffer<float>& buffer)
    {
        const int n = buffer.getNumSamples();
        if (n <= 0) return;

        const float* L = buffer.getReadPointer(0);
        const float* R = buffer.getNumChannels() > 1 ? buffer.getReadPointer(1) : L;

        ringL.push(L, n);
        ringR.push(R, n);

        double localSum = 0.0;
        for (int i = 0; i < n; ++i)
        {
            const float mono = 0.5f * (L[i] + R[i]);
            const float y = kHighPass.processSample(kShelf.processSample(mono));
            localSum += (double) y * y;
        }
        kSumSq.store(kSumSq.load() + localSum);
        kCount.store(kCount.load() + (long long) n);
    }

    void Analyzer::analysePitch(double& outF0, double& outPeriodic, double& outReverb)
    {
        outF0 = 0.0;
        outPeriodic = 0.0;
        outReverb = 0.0;

        const int n = kDsSize;
        const double dsr = sampleRate / (double) kDsFactor;

        // mean removal
        double mean = 0.0;
        for (int i = 0; i < n; ++i) mean += ds[(size_t) i];
        mean /= (double) n;
        for (int i = 0; i < n; ++i) ds[(size_t) i] -= (float) mean;

        double e0 = 0.0;
        for (int i = 0; i < n; ++i) e0 += (double) ds[(size_t) i] * ds[(size_t) i];
        if (e0 < 1e-9) return;

        const int minLag  = juce::jmax(2, (int) (dsr / 1200.0));
        const int maxLag  = (int) (dsr / 60.0);
        const int verbMin = juce::jmax(minLag, (int) (dsr * 0.005));
        const int verbMax = juce::jmin((int) (dsr * 0.050), n - 4);

        double bestR = 0.0, bestVerb = 0.0;
        int bestLag = 0;

        std::vector<double> r((size_t) (verbMax + 2), 0.0);

        for (int lag = minLag; lag <= verbMax; ++lag)
        {
            const int cnt = n - lag;
            double acc = 0.0, e1 = 0.0, e2 = 0.0;
            for (int i = 0; i < cnt; ++i)
            {
                const double a = ds[(size_t) i];
                const double b = ds[(size_t) (i + lag)];
                acc += a * b;
                e1  += a * a;
                e2  += b * b;
            }
            const double den = std::sqrt(e1 * e2);
            const double rr = den > 1e-12 ? acc / den : 0.0;
            r[(size_t) lag] = rr;

            if (lag <= maxLag && rr > bestR) { bestR = rr; bestLag = lag; }
            if (lag >= verbMin && rr > bestVerb) bestVerb = rr;
        }

        outPeriodic = bestR;
        outReverb = (double) juce::jlimit(0.0, 1.0, 1.0 - bestVerb);

        if (bestR < 0.45 || bestLag <= 0) return;

        // parabolic interpolation around the peak
        double refined = (double) bestLag;
        if (bestLag > minLag && bestLag < verbMax)
        {
            const double y0 = r[(size_t) (bestLag - 1)];
            const double y1 = r[(size_t) bestLag];
            const double y2 = r[(size_t) (bestLag + 1)];
            const double denom = 2.0 * (2.0 * y1 - y0 - y2);
            if (std::fabs(denom) > 1e-12)
                refined = (double) bestLag + (y2 - y0) / denom;
        }

        if (refined > 1.0)
            outF0 = dsr / refined;
    }

    void Analyzer::analyseFormants(const std::array<float, kCurvePoints>& curve, Metrics& m)
    {
        std::array<float, kCurvePoints> smooth{};
        for (int i = 1; i < kCurvePoints - 1; ++i)
            smooth[(size_t) i] = 0.25f * curve[(size_t) (i - 1)]
                               + 0.5f  * curve[(size_t) i]
                               + 0.25f * curve[(size_t) (i + 1)];
        smooth[0] = curve[0];
        smooth[kCurvePoints - 1] = curve[kCurvePoints - 1];

        struct Peak { float hz; float level; };
        std::vector<Peak> peaks;

        for (int i = 6; i < kCurvePoints - 6; ++i)
        {
            const float t = (float) i / (float) (kCurvePoints - 1);
            const float hz = 20.0f * std::pow(1000.0f, t);
            if (hz < 200.0f || hz > 5000.0f) continue;
            const float v = smooth[(size_t) i];
            if (v > smooth[(size_t) (i - 1)] && v > smooth[(size_t) (i + 1)]
                && v > -110.0f)
                peaks.push_back({ hz, v });
        }

        if (!peaks.empty())
        {
            std::sort(peaks.begin(), peaks.end(),
                      [](const Peak& a, const Peak& b) { return a.level > b.level; });
            m.formant1 = peaks[0].hz;
            if (peaks.size() > 1) m.formant2 = peaks[1].hz;
            if (peaks.size() > 2) m.formant3 = peaks[2].hz;
        }
    }

    void Analyzer::updateLoudnessHistogram(float lufsM)
    {
        if (!(lufsM > -70.0f)) return;
        const int idx = juce::jlimit(0, 99, (int) std::floor(lufsM + 70.0f));
        loudHist[(size_t) idx] += 1;
    }

    Metrics Analyzer::compute()
    {
        const int avail = juce::jmin(ringL.ready(), ringR.ready());
        if (avail < kFftSize)
            return last;

        ringL.pop(tmpL.data(), kFftSize);
        ringR.pop(tmpR.data(), kFftSize);

        // ---------------- time domain ----------------
        double sumL2 = 0, sumR2 = 0, sumLR = 0, sumM2 = 0, sumS2 = 0, sumDC = 0;
        double peak = 0, prevAbs = 0;
        int clips = 0, clipRuns = 0, run = 0;

        for (int i = 0; i < kFftSize; ++i)
        {
            const float l = tmpL[(size_t) i], r = tmpR[(size_t) i];
            const float mo = 0.5f * (l + r);
            const float sd = 0.5f * (l - r);
            tmpM[(size_t) i] = mo;

            sumL2 += (double) l * l;
            sumR2 += (double) r * r;
            sumLR += (double) l * r;
            sumM2 += (double) mo * mo;
            sumS2 += (double) sd * sd;
            sumDC += (double) mo;

            const double al = std::fabs((double) l), ar = std::fabs((double) r);
            const double am = al > ar ? al : ar;
            if (am > peak) peak = am;

            if (am >= 0.999)
            {
                ++clips;
                ++run;
            }
            else
            {
                if (run >= 3) ++clipRuns;
                run = 0;
            }
            prevAbs = am;
        }
        if (run >= 3) ++clipRuns;
        juce::ignoreUnused(prevAbs);

        const double totalPower = sumM2 / (double) kFftSize;
        const double rmsDom = std::sqrt(totalPower);
        const double rmsL = std::sqrt(sumL2 / (double) kFftSize);
        const double rmsR = std::sqrt(sumR2 / (double) kFftSize);
        const double corrDenom = rmsL * rmsR;

        // true peak (4x Catmull-Rom)
        const double samplePeak = peak;
        double truePeak = samplePeak;
        {
            for (int i = 1; i < kFftSize - 2; ++i)
            {
                const float p0 = tmpM[(size_t) (i - 1)];
                const float p1 = tmpM[(size_t) i];
                const float p2 = tmpM[(size_t) (i + 1)];
                const float p3 = tmpM[(size_t) (i + 2)];
                for (int s = 1; s < 4; ++s)
                {
                    const float t = (float) s * 0.25f;
                    const float t2 = t * t, t3 = t2 * t;
                    const float v = 0.5f * (2.0f * p1
                        + (-p0 + p2) * t
                        + (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3) * t2
                        + (-p0 + 3.0f * p1 - 3.0f * p2 + p3) * t3);
                    if (std::fabs((double) v) > truePeak) truePeak = std::fabs((double) v);
                }
            }
        }

        // ---------------- envelope @ 500 Hz ----------------
        const int envStep = juce::jmax(1, (int) (sampleRate / 500.0));
        const int envN = kFftSize / envStep;
        if ((int) env.size() < envN) env.resize((size_t) envN, 0.0f);
        for (int b = 0; b < envN; ++b)
        {
            double s = 0.0;
            const int i0 = b * envStep;
            for (int i = i0; i < i0 + envStep; ++i)
                s += (double) tmpM[(size_t) i] * tmpM[(size_t) i];
            env[(size_t) b] = (float) std::sqrt(s / (double) envStep);
        }

        // ---------------- spectrum ----------------
        for (int i = 0; i < kFftSize; ++i)
            fftData[(size_t) i] = tmpM[(size_t) i] * window[(size_t) i];
        for (int i = kFftSize; i < kFftSize * 2; ++i)
            fftData[(size_t) i] = 0.0f;

        fft.performFrequencyOnlyForwardTransform(fftData.data(), true);

        const double binHz = sampleRate / (double) kFftSize;
        const int nBins = kFftSize / 2;
        const int kLo = juce::jmax(1, (int) std::ceil(20.0 / binHz));
        const int kHi = juce::jmin(nBins - 1, (int) std::floor(20000.0 / binHz));

        double specTotal = 0.0;
        for (int k = kLo; k <= kHi; ++k)
            specTotal += (double) fftData[(size_t) k] * (double) fftData[(size_t) k];

        const double pScale = specTotal > 1e-20 ? totalPower / specTotal : 0.0;

        auto bandPower = [&](double loHz, double hiHz)
        {
            const int k0 = juce::jmax(kLo, (int) std::ceil(loHz / binHz));
            const int k1 = juce::jmin(kHi, (int) std::floor(hiHz / binHz));
            if (k1 < k0) return 0.0;
            double e = 0.0;
            for (int k = k0; k <= k1; ++k)
                e += (double) fftData[(size_t) k] * (double) fftData[(size_t) k];
            return pScale * e;
        };

        Metrics m;
        m.rmsDb      = toDb((float) rmsDom);
        m.peakDb     = toDb((float) samplePeak);
        m.truePeakDb = toDb((float) truePeak);
        m.crest      = rmsDom > 1e-7 ? (float) (samplePeak / rmsDom) : 0.0f;
        m.corr       = (float) juce::jlimit(-1.0, 1.0,
                          corrDenom > 1e-12 ? (sumLR / kFftSize) / corrDenom : 0.0);
        m.width      = (float) (sumM2 > 1e-12 ? std::sqrt((sumS2 / kFftSize) / totalPower) : 0.0);
        m.clips      = clips;
        m.clipRuns   = clipRuns;
        m.dcOffset   = rmsDom > 1e-7 ? (float) (sumDC / kFftSize) : 0.0f;
        m.monoLoss   = (float) (sumL2 > 1e-12 && sumR2 > 1e-12
                        ? 10.0 * std::log10(juce::jmax(1e-20, totalPower /
                            ((sumL2 + sumR2) / (2.0 * (double) kFftSize))))
                        : 0.0);
        m.valid = true;

        for (int b = 0; b < kBandCount; ++b)
        {
            const double c = (double) kCentres[(size_t) b];
            double lo = c * std::pow(2.0, -1.0 / 6.0);
            double hi = c * std::pow(2.0,  1.0 / 6.0);
            if (b == 0) lo = 20.0;
            if (b == kBandCount - 1) hi = juce::jmin(20000.0, sampleRate * 0.5 - 1.0);
            m.bands[(size_t) b] = toDb((float) std::sqrt(bandPower(lo, hi)));
        }

        for (int i = 0; i < kCurvePoints; ++i)
        {
            const double t = (double) i / (double) (kCurvePoints - 1);
            const double f = 20.0 * std::pow(1000.0, t);
            m.curve[(size_t) i] = toDb((float) std::sqrt(
                bandPower(f * std::pow(2.0, -1.0 / 12.0), f * std::pow(2.0, 1.0 / 12.0))));
        }

        const double pLow  = bandPower(20.0, 200.0);
        const double pMid  = bandPower(200.0, 2000.0);
        const double pHigh = bandPower(2000.0, 20000.0);
        const double pAll  = juce::jmax(1e-20, pLow + pMid + pHigh);
        m.lowPct  = (float) (pLow / pAll);
        m.midPct  = (float) (pMid / pAll);
        m.highPct = (float) (pHigh / pAll);
        m.deessDb = toDb((float) std::sqrt(bandPower(6000.0, 10000.0)));

        {
            double num = 0.0, den = 0.0;
            for (int k = kLo; k <= kHi; ++k)
            {
                const double p = (double) fftData[(size_t) k] * (double) fftData[(size_t) k];
                num += (double) k * binHz * p;
                den += p;
            }
            m.centroid = den > 1e-20 ? (float) (num / den) : 0.0f;
        }

        {
            const int f0 = juce::jmax(kLo, (int) std::ceil(100.0 / binHz));
            const int f1 = juce::jmin(kHi, (int) std::floor(10000.0 / binHz));
            double sumLog = 0.0, sumLin = 0.0;
            int cnt = 0;
            for (int k = f0; k <= f1; ++k)
            {
                const double p = (double) fftData[(size_t) k] * (double) fftData[(size_t) k] + 1e-20;
                sumLog += std::log(p);
                sumLin += p;
                ++cnt;
            }
            if (cnt > 0 && sumLin > 0)
                m.flatness = (float) juce::jlimit(0.0, 1.0,
                                std::exp(sumLog / cnt) / (sumLin / cnt));
        }

        {
            double sx = 0, sy = 0, sxx = 0, sxy = 0;
            int n = 0;
            for (int b = 7; b <= 27; ++b)
            {
                const double x = std::log2((double) kCentres[(size_t) b]);
                const double y = (double) m.bands[(size_t) b];
                if (!(y > -119.0)) continue;
                sx += x; sy += y; sxx += x * x; sxy += x * y; ++n;
            }
            const double det = (double) n * sxx - sx * sx;
            m.tilt = (n > 2 && std::fabs(det) > 1e-9)
                   ? (float) (((double) n * sxy - sx * sy) / det) : 0.0f;
        }

        analyseFormants(m.curve, m);

        // ---------------- pitch / reverb ----------------
        {
            for (int i = 0; i < kDsSize; ++i)
            {
                double s = 0.0;
                for (int j = 0; j < kDsFactor; ++j)
                    s += (double) tmpM[(size_t) (i * kDsFactor + j)];
                ds[(size_t) i] = (float) (s / kDsFactor);
            }

            double f0 = 0.0, periodic = 0.0, reverb = 0.0;
            analysePitch(f0, periodic, reverb);
            m.drr = (float) reverb;

            if (f0 > 30.0 && f0 < 1500.0)
            {
                m.f0 = (float) f0;
                const double note = 69.0 + 12.0 * std::log2((double) f0 / 440.0);
                m.noteNumber = (float) note;
                m.centsDev = (float) ((note - std::round(note)) * 100.0);

                f0History.push_back((float) f0);
                while (f0History.size() > 48) f0History.pop_front();
                centsHistory.push_back(m.centsDev);
                while (centsHistory.size() > 180) centsHistory.pop_front();

                // vibrato estimate from recent pitch track
                if (f0History.size() >= 12)
                {
                    double mean = 0.0;
                    for (float v : f0History) mean += std::log2((double) v);
                    mean /= (double) f0History.size();

                    double var = 0.0;
                    int zc = 0;
                    float prev = 0.0f;
                    for (float v : f0History)
                    {
                        const float cents = (float) (1200.0 * (std::log2((double) v) - mean));
                        var += (double) cents * cents;
                        if ((cents > 0.0f) != (prev > 0.0f) && prev != 0.0f) ++zc;
                        prev = cents;
                    }
                    m.vibratoDepth = (float) std::sqrt(var / (double) f0History.size());
                    const double spanSec = (double) f0History.size() * 0.17;
                    m.vibratoRate = (float) (spanSec > 0.2 ? (zc / 2.0) / spanSec : 0.0);
                }

                // harmonic vs noise energy
                double harmE = 0.0;
                for (int h = 1; h <= 40; ++h)
                {
                    const double fh = f0 * h;
                    if (fh > 20000.0) break;
                    const int kc = (int) std::round(fh / binHz);
                    for (int k = kc - 2; k <= kc + 2; ++k)
                        if (k >= kLo && k <= kHi)
                            harmE += (double) fftData[(size_t) k] * (double) fftData[(size_t) k];
                }
                harmE *= pScale;
                const double noiseE = juce::jmax(0.0, totalPower - harmE);
                m.breathiness = totalPower > 1e-12 ? (float) (noiseE / totalPower) : 0.0f;
                m.hnr = (float) (10.0 * std::log10(juce::jmax(1e-20, harmE) /
                                                   juce::jmax(1e-20, noiseE)));
            }
            else
            {
                m.breathiness = 1.0f;
            }
        }

        // ---------------- envelope features ----------------
        {
            int peakIdx = 0;
            float pk = 0.0f;
            for (int i = 0; i < envN; ++i)
                if (env[(size_t) i] > pk) { pk = env[(size_t) i]; peakIdx = i; }

            if (pk > 0.01f)
            {
                int i = peakIdx;
                while (i > 0 && env[(size_t) i] > pk * 0.1f) --i;
                int j = peakIdx;
                while (j < envN - 1 && env[(size_t) j] > pk * 0.1f) ++j;
                m.attackMs = (float) ((peakIdx - i) / 500.0 * 1000.0);
                m.decayMs  = (float) ((j - peakIdx) / 500.0 * 1000.0);
            }
        }

        // ---------------- loudness ----------------
        {
            const double kss = kSumSq.exchange(0.0);
            const long long kc = kCount.exchange(0);
            if (kc > 0)
            {
                const double ms = kss / (double) kc;
                if (ms > 1e-12)
                {
                    m.lufsM = (float) (-0.691 + 10.0 * std::log10(ms));
                    lufsSmoothed = lufsSmoothed > 0.0 ? (0.6 * lufsSmoothed + 0.4 * ms) : ms;
                    m.lufsS = (float) (-0.691 + 10.0 * std::log10(juce::jmax(1e-20, lufsSmoothed)));
                }
            }

            if (m.lufsM > -119.0f)
                updateLoudnessHistogram(m.lufsM);

            // integrated with BS.1770 gating
            double sumLin = 0.0;
            long cnt = 0;
            for (int i = 0; i < 100; ++i)
            {
                if (loudHist[(size_t) i] <= 0) continue;
                const double lu = -70.0 + (double) i + 0.5;
                sumLin += (double) loudHist[(size_t) i] * std::pow(10.0, lu / 10.0);
                cnt += loudHist[(size_t) i];
            }
            if (cnt > 0 && sumLin > 0)
            {
                const double meanLu = 10.0 * std::log10(sumLin / (double) cnt);
                const double gate = meanLu - 10.0;

                double sumG = 0.0;
                long cntG = 0;
                for (int i = 0; i < 100; ++i)
                {
                    if (loudHist[(size_t) i] <= 0) continue;
                    const double lu = -70.0 + (double) i + 0.5;
                    if (lu < gate) continue;
                    sumG += (double) loudHist[(size_t) i] * std::pow(10.0, lu / 10.0);
                    cntG += loudHist[(size_t) i];
                }
                if (cntG > 0 && sumG > 0)
                    m.lufsI = (float) (10.0 * std::log10(sumG / (double) cntG));

                // LRA = 10th .. 95th percentile of short-term loudness
                long total = 0;
                for (int i = 0; i < 100; ++i) total += loudHist[(size_t) i];
                if (total > 20)
                {
                    const long lo = (long) (total * 0.10);
                    const long hi = (long) (total * 0.95);
                    long acc = 0;
                    float loLu = -70.0f, hiLu = -70.0f;
                    for (int i = 0; i < 100; ++i)
                    {
                        acc += loudHist[(size_t) i];
                        if (acc >= lo && loLu < -69.0f) loLu = -70.0f + (float) i;
                        if (acc >= hi) { hiLu = -70.0f + (float) i; break; }
                    }
                    m.lra = juce::jmax(0.0f, hiLu - loLu);
                }
            }
        }

        m.plr = (m.truePeakDb > -119.0f && m.lufsS > -119.0f) ? (m.truePeakDb - m.lufsS) : 0.0f;

        // ---------------- transient / events ----------------
        {
            const double now = juce::Time::getMillisecondCounterHiRes() * 0.001;
            if (rmsDom > 1e-4)
            {
                if (rmsDom > (double) prevFrameRms * 1.5)
                    attackTimes.push_back(now);
                while (!attackTimes.empty() && now - attackTimes.front() > 3.0)
                    attackTimes.pop_front();
            }
            else
            {
                attackTimes.clear();
            }
            m.transients = (float) (attackTimes.size() / 3.0);
            prevFrameRms = (float) rmsDom;
        }

        {
            float lowDb = 0.0f;
            for (int b = 0; b <= 3; ++b) lowDb = juce::jmax(lowDb, m.bands[(size_t) b]);
            m.plosive = (m.rmsDb > -45.0f) && (lowDb > prevLowDb + 8.0f) && (lowDb > -50.0f);
            prevLowDb = lowDb;

            const float sib = bandPower(6000.0, 10000.0);
            const float body = bandPower(2000.0, 5000.0);
            m.sibilant = sib > 1e-14f && body > 1e-14f
                      && (10.0f * std::log10(sib / body) > 6.0f)
                      && m.rmsDb > -50.0f;

            m.inverted = m.corr < -0.4f && m.rmsDb > -55.0f;
            m.clipped  = m.clipRuns > 0;

            if (m.rmsDb < noiseFloor) noiseFloor = m.rmsDb;
            else noiseFloor = juce::jmin(noiseFloor + 0.03f, m.rmsDb);
            m.noiseFloorDb = noiseFloor;
        }

        // ---------------- history ----------------
        {
            juce::ScopedLock sl(histLock);
            spectro.push_back(m.bands);
            while (spectro.size() > 180) spectro.pop_front();

            levelHist.push_back(m.rmsDb);
            while (levelHist.size() > 180) levelHist.pop_front();

            for (int i = 0; i < envN; ++i)
                envelopeHist.push_back(env[(size_t) i] * 4.0f);
            while (envelopeHist.size() > 1000) envelopeHist.pop_front();
        }

        last = m;
        return m;
    }

    // ------------------------------------------------------------------ //
    void Analyzer::getSpectrogram(std::vector<std::array<float, kBandCount>>& out)
    {
        juce::ScopedLock sl(histLock);
        out.assign(spectro.begin(), spectro.end());
    }

    void Analyzer::getPitchHistory(std::vector<float>& out)
    {
        juce::ScopedLock sl(histLock);
        out.assign(centsHistory.begin(), centsHistory.end());
    }

    void Analyzer::getLevelHistory(std::vector<float>& out)
    {
        juce::ScopedLock sl(histLock);
        out.assign(levelHist.begin(), levelHist.end());
    }

    void Analyzer::getEnvelope(std::vector<float>& out)
    {
        juce::ScopedLock sl(histLock);
        out.assign(envelopeHist.begin(), envelopeHist.end());
    }

    void Analyzer::takeReference()
    {
        reference = last;
        refValid = true;
    }
}