#include "PluginEditor.h"
#include "PluginProcessor.h"
#include "Analyzer.h"
#include "protocol.h"

namespace
{
    const juce::Colour kBg      (0xff131417);
    const juce::Colour kPanel   (0xff1b1d21);
    const juce::Colour kPanel2  (0xff22252a);
    const juce::Colour kGrid    (0xff272b31);
    const juce::Colour kText    (0xffe6e8ea);
    const juce::Colour kDim     (0xff7b828b);
    const juce::Colour kAccent  (0xff4da3ff);
    const juce::Colour kGood    (0xff4cd97b);
    const juce::Colour kWarn    (0xffe0a83c);
    const juce::Colour kBad     (0xffe05555);
    const juce::Colour kViolet  (0xff8a7bff);
    const juce::Colour kTeal    (0xff46e0d0);

    constexpr float kDbTop    = -10.0f;
    constexpr float kDbBottom = -90.0f;

    juce::Font fUi(float size, bool bold = false)
    {
        return juce::Font("Segoe UI", size, bold ? juce::Font::bold : juce::Font::plain);
    }

    juce::Font fNum(float size, bool bold = true)
    {
        return juce::Font("Consolas", size, bold ? juce::Font::bold : juce::Font::plain);
    }

    float dbToY(float db, juce::Rectangle<float> r)
    {
        const float t = juce::jlimit(0.0f, 1.0f, (db - kDbBottom) / (kDbTop - kDbBottom));
        return r.getBottom() - t * r.getHeight();
    }

    float freqToX(float hz, juce::Rectangle<float> r)
    {
        const float t = juce::jlimit(0.0f, 1.0f,
                                     std::log10(juce::jmax(20.0f, hz) / 20.0f) / std::log10(1000.0f));
        return r.getX() + t * r.getWidth();
    }

    juce::String db1(float v)
    {
        if (v <= -119.0f) return "-inf";
        return juce::String(v, 1);
    }

    juce::String hzStr(float v)
    {
        if (!(v > 1.0f)) return "--";
        if (v >= 1000.0f) return juce::String(v / 1000.0f, 2) + "k";
        return juce::String(v, 0);
    }

    juce::String noteName(float midi)
    {
        if (!(midi > 0.0f)) return "--";
        static const char* names[] = { "C", "C#", "D", "D#", "E", "F",
                                       "F#", "G", "G#", "A", "A#", "B" };
        int n = (int) std::round(midi);
        int oct = n / 12 - 1;
        int pc = ((n % 12) + 12) % 12;
        return juce::String(names[pc]) + juce::String(oct);
    }
}

MixAgentAudioProcessorEditor::MixAgentAudioProcessorEditor(MixAgentAudioProcessor& p)
    : AudioProcessorEditor(&p), processor(p)
{
    setSize(760, 600);
    startTimer(60);
}

MixAgentAudioProcessorEditor::~MixAgentAudioProcessorEditor()
{
    stopTimer();
}

void MixAgentAudioProcessorEditor::timerCallback()
{
    metrics   = processor.snapshotMetrics();
    connected = processor.commsConnected();

    if (metrics.valid)
    {
        const float a = primed ? 0.45f : 1.0f;
        for (int i = 0; i < ma::kCurvePoints; ++i)
        {
            const float v = metrics.curve[(size_t) i];
            dispCurve[(size_t) i] += (v - dispCurve[(size_t) i]) * a;
        }
        for (int i = 0; i < ma::kBandCount; ++i)
        {
            const float v = metrics.bands[(size_t) i];
            dispBands[(size_t) i] += (v - dispBands[(size_t) i]) * a;
        }
        primed = true;
    }

    if (tab == 0) processor.copySpectrogram(spectro);
    else if (tab == 2)
    {
        processor.copyPitchHistory(pitchHist);
        processor.copyEnvelope(envelope);
    }
    else if (tab == 1)
    {
        processor.copyLevelHistory(levelHist);
        processor.copyEnvelope(envelope);
    }

    repaint();
}

void MixAgentAudioProcessorEditor::mouseDown(const juce::MouseEvent& e)
{
    for (int i = 0; i < 4; ++i)
        if (tabRects[i].contains(e.getPosition()))
        {
            tab = i;
            repaint();
            return;
        }
}

void MixAgentAudioProcessorEditor::paint(juce::Graphics& g)
{
    g.fillAll(kBg);

    auto bounds = getLocalBounds().reduced(12);

    drawHeader(g, bounds.removeFromTop(36));
    bounds.removeFromTop(6);
    drawTabBar(g, bounds.removeFromTop(28));
    bounds.removeFromTop(8);

    auto footer = bounds.removeFromBottom(16);
    bounds.removeFromBottom(4);

    switch (tab)
    {
        case 0: drawSpectrumTab(g, bounds); break;
        case 1: drawDynamicsTab(g, bounds); break;
        case 2: drawVoiceTab(g, bounds);    break;
        default: drawStatusTab(g, bounds);  break;
    }

    drawFooter(g, footer);
}

void MixAgentAudioProcessorEditor::drawHeader(juce::Graphics& g, juce::Rectangle<int> r)
{
    g.setColour(connected ? kGood : kBad);
    g.fillEllipse((float) r.getX(), (float) (r.getY() + r.getHeight() / 2 - 6), 12.0f, 12.0f);

    auto text = r.withTrimmedLeft(22);
    auto right = text.removeFromRight(380);

    g.setColour(kText);
    g.setFont(fUi(20.0f, true));
    g.drawText(processor.getLabel(), text, juce::Justification::centredLeft);

    const juce::String status = connected ? "daemon ONLINE" : "daemon OFFLINE";
    g.setColour(connected ? kDim : kBad);
    g.setFont(fNum(12.0f, false));
    g.drawText(status, right.removeFromRight(130), juce::Justification::centredRight);

    g.setColour(kDim);
    g.setFont(fNum(11.0f, false));
    g.drawText("QIANLE@MU STUDIO  ·  v2.0", right, juce::Justification::centredRight);
}

void MixAgentAudioProcessorEditor::drawTabBar(juce::Graphics& g, juce::Rectangle<int> r)
{
    static const char* names[4] = { "SPECTRUM", "DYNAMICS", "VOICE", "STATUS" };
    const int w = r.getWidth() / 4;

    for (int i = 0; i < 4; ++i)
    {
        tabRects[i] = juce::Rectangle<int>(r.getX() + i * w, r.getY(), w - 4, r.getHeight());

        g.setColour(i == tab ? kPanel2 : kBg);
        g.fillRoundedRectangle(tabRects[i].toFloat(), 4.0f);

        if (i == tab)
        {
            g.setColour(kAccent);
            g.fillRect(tabRects[i].removeFromBottom(2));
        }

        g.setColour(i == tab ? kText : kDim);
        g.setFont(fNum(11.0f, true));
        g.drawText(names[i], tabRects[i], juce::Justification::centred);
    }
}

// --------------------------------------------------------------------------- //
void MixAgentAudioProcessorEditor::plotCurve(juce::Graphics& g, juce::Rectangle<int> area,
                                             const std::vector<float>& data,
                                             float lo, float hi,
                                             juce::Colour colour, bool fill, int maxPoints)
{
    if (data.size() < 2) return;

    auto plot = area.toFloat();

    juce::Path path;
    const int n = juce::jmin((int) data.size(), maxPoints);
    const int start = (int) data.size() - n;

    for (int i = 0; i < n; ++i)
    {
        const float x = plot.getX() + plot.getWidth() * (float) i / (float) juce::jmax(1, n - 1);
        const float v = data[(size_t) (start + i)];
        const float t = juce::jlimit(0.0f, 1.0f, (v - lo) / (hi - lo));
        const float y = plot.getBottom() - t * plot.getHeight();
        if (i == 0) path.startNewSubPath(x, y);
        else path.lineTo(x, y);
    }

    if (fill)
    {
        juce::Path f(path);
        f.lineTo(plot.getRight(), plot.getBottom());
        f.lineTo(plot.getX(), plot.getBottom());
        f.closeSubPath();
        g.setColour(colour.withAlpha(0.18f));
        g.fillPath(f);
    }

    g.setColour(colour);
    g.strokePath(path, juce::PathStrokeType(1.6f));
}

void MixAgentAudioProcessorEditor::drawSpectrumTab(juce::Graphics& g, juce::Rectangle<int> area)
{
    auto top = area.removeFromTop(210);
    auto r = top.toFloat();

    g.setColour(kPanel);
    g.fillRoundedRectangle(r, 6.0f);

    auto plot = r.reduced(8.0f, 8.0f);
    plot.removeFromBottom(14.0f);

    g.setFont(fNum(9.0f, false));
    for (float db = kDbTop; db >= kDbBottom; db -= 20.0f)
    {
        const float y = dbToY(db, plot);
        g.setColour(kGrid);
        g.drawHorizontalLine((int) y, plot.getX(), plot.getRight());
        g.setColour(juce::Colour(0xff4e555e));
        g.drawText(juce::String((int) db),
                   juce::Rectangle<int>((int) plot.getX() + 2, (int) y - 11, 30, 10),
                   juce::Justification::centredLeft);
    }

    static const float marks[] = { 20.f, 50.f, 100.f, 200.f, 500.f, 1000.f, 2000.f, 5000.f, 10000.f, 20000.f };
    static const char* labels[] = { "20", "50", "100", "200", "500", "1k", "2k", "5k", "10k", "20k" };
    for (int i = 0; i < 10; ++i)
    {
        const float x = freqToX(marks[i], plot);
        g.setColour(kGrid);
        g.drawVerticalLine((int) x, plot.getY(), plot.getBottom());
        g.setColour(juce::Colour(0xff4e555e));
        g.drawText(labels[i],
                   juce::Rectangle<int>((int) x - 16, (int) plot.getBottom() + 1, 34, 12),
                   juce::Justification::centred);
    }

    if (!metrics.valid)
    {
        g.setColour(kDim);
        g.setFont(fNum(12.0f, false));
        g.drawText("waiting for audio ...", top, juce::Justification::centred);
        return;
    }

    juce::Path curve;
    for (int i = 0; i < ma::kCurvePoints; ++i)
    {
        const float t  = (float) i / (float) (ma::kCurvePoints - 1);
        const float hz = 20.0f * std::pow(1000.0f, t);
        const float x  = freqToX(hz, plot);
        const float y  = dbToY(dispCurve[(size_t) i], plot);
        if (i == 0) curve.startNewSubPath(x, y);
        else curve.lineTo(x, y);
    }

    juce::Path filled(curve);
    filled.lineTo(plot.getRight(), plot.getBottom());
    filled.lineTo(plot.getX(), plot.getBottom());
    filled.closeSubPath();

    g.setColour(kAccent.withAlpha(0.14f));
    g.fillPath(filled);
    g.setColour(kAccent);
    g.strokePath(curve, juce::PathStrokeType(1.8f));

    // 31 band dots
    g.setColour(juce::Colour(0xff9fd0ff));
    for (int i = 0; i < ma::kBandCount; ++i)
    {
        const float x = freqToX(ma::kCentres[(size_t) i], plot);
        const float y = dbToY(dispBands[(size_t) i], plot);
        g.fillEllipse(x - 1.5f, y - 1.5f, 3.0f, 3.0f);
    }

    area.removeFromTop(6);

    // ---- 31 band bars ----
    auto barsArea = area.removeFromTop(110);
    auto br = barsArea.toFloat();
    g.setColour(kPanel);
    g.fillRoundedRectangle(br, 6.0f);

    auto bp = br.reduced(8.0f, 6.0f);
    auto blabel = bp.removeFromBottom(13.0f);

    const int n = ma::kBandCount;
    const float gap = 2.0f;
    const float bw = (bp.getWidth() - gap * (float) (n - 1)) / (float) n;

    for (int i = 0; i < n; ++i)
    {
        const float x = bp.getX() + (float) i * (bw + gap);
        juce::Rectangle<float> bar(x, bp.getY(), bw, bp.getHeight());

        g.setColour(juce::Colour(0xff25292f));
        g.fillRect(bar);

        const float db = dispBands[(size_t) i];
        const float frac = juce::jlimit(0.0f, 1.0f, (db - kDbBottom) / (kDbTop - kDbBottom));

        const float t = (float) i / (float) (n - 1);
        juce::Colour c = kViolet.interpolatedWith(kAccent, juce::jmin(1.0f, t * 2.0f));
        c = c.interpolatedWith(kTeal, juce::jmax(0.0f, t * 2.0f - 1.0f));

        g.setColour(c);
        g.fillRect(bar.removeFromBottom(bar.getHeight() * frac));

        if (i % 3 == 0)
        {
            g.setColour(juce::Colour(0xff5d646d));
            g.setFont(fNum(9.0f, false));
            g.drawText(ma::bandLabel(i),
                       juce::Rectangle<int>((int) (x - 6.0f), (int) blabel.getY(),
                                            (int) (bw + 12.0f), (int) blabel.getHeight()),
                       juce::Justification::centred);
        }
    }

    area.removeFromTop(6);

    // ---- waterfall ----
    auto wfArea = area;
    auto wr = wfArea.toFloat();
    g.setColour(kPanel);
    g.fillRoundedRectangle(wr, 6.0f);

    auto wp = wr.reduced(8.0f, 8.0f);
    g.setColour(kDim);
    g.setFont(fNum(10.0f, true));
    g.drawText("SPECTROGRAM  (last ~30 s, 1/3 oct x time)",
               wfArea.reduced(10, 6), juce::Justification::topLeft);

    auto img = wp.withTrimmedTop(14.0f);
    const int cols = 72;
    const int rows = ma::kBandCount;

    if ((int) spectro.size() >= 2)
    {
        const float colW = img.getWidth() / (float) cols;
        const float rowH = img.getHeight() / (float) rows;

        for (int c = 0; c < cols; ++c)
        {
            const int idx = (int) ((float) c / (float) (cols - 1)
                                   * (float) (spectro.size() - 1));
            const auto& frame = spectro[(size_t) idx];

            for (int bi = 0; bi < rows; ++bi)
            {
                const float db = frame[(size_t) bi];
                const float t = juce::jlimit(0.0f, 1.0f, (db - (-80.0f)) / 60.0f);

                juce::Colour c1 = juce::Colour(0xff101a2c)
                                    .interpolatedWith(juce::Colour(0xff2a5fa0), t * 1.6f);
                c1 = c1.interpolatedWith(juce::Colour(0xff46e0d0), juce::jmax(0.0f, t * 1.6f - 0.6f));
                c1 = c1.interpolatedWith(juce::Colour(0xffffe08a), juce::jmax(0.0f, t * 1.6f - 1.2f));

                g.setColour(c1);
                g.fillRect(img.getX() + (float) c * colW,
                           img.getBottom() - (float) (bi + 1) * rowH,
                           colW + 0.5f, rowH + 0.5f);
            }
        }
    }
}

void MixAgentAudioProcessorEditor::drawDynamicsTab(juce::Graphics& g, juce::Rectangle<int> area)
{
    // ---- big number row ----
    struct Box { const char* key; juce::String value; juce::Colour col; };
    std::vector<Box> boxes;

    boxes.push_back({ "LUFS-I", db1(metrics.lufsI), kAccent });
    boxes.push_back({ "LUFS-S", db1(metrics.lufsS), kAccent });
    boxes.push_back({ "TRUE PEAK", db1(metrics.truePeakDb), kWarn });
    boxes.push_back({ "LRA", juce::String(metrics.lra, 1), kTeal });
    boxes.push_back({ "PLR", juce::String(metrics.plr, 1), kGood });

    auto row = area.removeFromTop(76);
    const int bw = row.getWidth() / 5;

    for (int i = 0; i < 5; ++i)
    {
        auto cell = juce::Rectangle<int>(row.getX() + i * bw, row.getY(), bw - 6, row.getHeight());
        g.setColour(kPanel);
        g.fillRoundedRectangle(cell.toFloat(), 6.0f);

        g.setColour(kDim);
        g.setFont(fNum(10.0f, true));
        g.drawText(boxes[(size_t) i].key, cell.reduced(8, 6).removeFromTop(14),
                   juce::Justification::centredLeft);

        g.setColour(boxes[(size_t) i].col);
        g.setFont(fNum(22.0f, true));
        g.drawText(boxes[(size_t) i].value, cell.reduced(8, 6).withTrimmedTop(12),
                   juce::Justification::centredLeft);
    }

    area.removeFromTop(6);

    // ---- level history ----
    auto hist = area.removeFromTop(130);
    g.setColour(kPanel);
    g.fillRoundedRectangle(hist.toFloat(), 6.0f);

    g.setColour(kDim);
    g.setFont(fNum(10.0f, true));
    g.drawText("LEVEL HISTORY  (RMS, last ~30 s)", hist.reduced(10, 6), juce::Justification::topLeft);

    auto hp = hist.reduced(8, 8).withTrimmedTop(14.0f).toFloat();
    for (float db = 0.0f; db >= -60.0f; db -= 20.0f)
    {
        const float t = (db + 60.0f) / 60.0f;
        const float y = hp.getBottom() - t * hp.getHeight();
        g.setColour(kGrid);
        g.drawHorizontalLine((int) y, hp.getX(), hp.getRight());
        g.setColour(juce::Colour(0xff4e555e));
        g.setFont(fNum(9.0f, false));
        g.drawText(juce::String((int) db),
                   juce::Rectangle<int>((int) hp.getX() + 2, (int) y - 10, 26, 10),
                   juce::Justification::centredLeft);
    }
    plotCurve(g, hp.toNearestInt(), levelHist, -60.0f, 0.0f, kAccent, true, 180);

    area.removeFromTop(6);

    // ---- envelope + transient info ----
    auto envArea = area.removeFromTop(120);
    g.setColour(kPanel);
    g.fillRoundedRectangle(envArea.toFloat(), 6.0f);

    g.setColour(kDim);
    g.setFont(fNum(10.0f, true));
    g.drawText("ENVELOPE  (last ~2 s @500 Hz)", envArea.reduced(10, 6), juce::Justification::topLeft);

    auto ep = envArea.reduced(8, 8).withTrimmedTop(14.0f).toFloat();
    std::vector<float> envNorm;
    envNorm.reserve(envelope.size());
    for (float v : envelope) envNorm.push_back(v > 1.0f ? 1.0f : v);
    plotCurve(g, ep.toNearestInt(), envNorm, 0.0f, 1.0f, kTeal, true, 900);

    area.removeFromTop(6);

    // ---- text grid ----
    auto grid = area;
    g.setColour(kPanel);
    g.fillRoundedRectangle(grid.toFloat(), 6.0f);

    auto inner = grid.reduced(12, 10);
    const int colW = inner.getWidth() / 2;
    auto colA = inner.removeFromLeft(colW);
    auto colB = inner;

    auto line = [&](juce::Rectangle<int> r, int idx, const juce::String& k,
                    const juce::String& v, juce::Colour c)
    {
        const int h = 22;
        g.setColour(kDim);
        g.setFont(fNum(11.0f, false));
        g.drawText(k, juce::Rectangle<int>(r.getX(), r.getY() + idx * h, 150, h),
                   juce::Justification::centredLeft);
        g.setColour(c);
        g.setFont(fNum(12.0f, true));
        g.drawText(v, juce::Rectangle<int>(r.getX() + 150, r.getY() + idx * h,
                                           r.getWidth() - 160, h),
                   juce::Justification::centredRight);
    };

    line(colA, 0, "RMS", db1(metrics.rmsDb) + " dB", kText);
    line(colA, 1, "Peak (sample)", db1(metrics.peakDb) + " dB", kText);
    line(colA, 2, "Crest factor", juce::String(metrics.crest, 2),
         metrics.crest >= 2.5f ? kGood : (metrics.crest >= 1.8f ? kWarn : kBad));
    line(colA, 3, "Attack", juce::String(metrics.attackMs, 0) + " ms", kText);
    line(colA, 4, "Decay", juce::String(metrics.decayMs, 0) + " ms", kText);

    line(colB, 0, "Transients", juce::String(metrics.transients, 1) + " / s", kText);
    line(colB, 1, "Clip runs", juce::String(metrics.clipRuns),
         metrics.clipRuns > 0 ? kBad : kGood);
    line(colB, 2, "Noise floor", db1(metrics.noiseFloorDb) + " dB", kDim);
    line(colB, 3, "DC offset", juce::String(metrics.dcOffset, 5), kDim);
    line(colB, 4, "Mono loss", juce::String(metrics.monoLoss, 2) + " dB",
         metrics.monoLoss > -1.0f ? kGood : (metrics.monoLoss > -3.0f ? kWarn : kBad));
}

void MixAgentAudioProcessorEditor::drawVoiceTab(juce::Graphics& g, juce::Rectangle<int> area)
{
    // ---- pitch curve ----
    auto pArea = area.removeFromTop(150);
    g.setColour(kPanel);
    g.fillRoundedRectangle(pArea.toFloat(), 6.0f);

    g.setColour(kDim);
    g.setFont(fNum(10.0f, true));
    g.drawText("PITCH  (deviation from nearest semitone, +/-50 cents)",
               pArea.reduced(10, 6), juce::Justification::topLeft);

    auto pp = pArea.reduced(8, 8).withTrimmedTop(14.0f).toFloat();

    // zero line
    const float zeroY = pp.getCentreY();
    g.setColour(kGrid);
    g.drawHorizontalLine((int) zeroY, pp.getX(), pp.getRight());
    g.setColour(juce::Colour(0xff4e555e));
    g.setFont(fNum(9.0f, false));
    g.drawText("0", juce::Rectangle<int>((int) pp.getX() + 2, (int) zeroY - 10, 20, 10),
               juce::Justification::centredLeft);

    plotCurve(g, pp.toNearestInt(), pitchHist, -50.0f, 50.0f, kViolet, false, 180);

    area.removeFromTop(6);

    // ---- numbers ----
    auto row = area.removeFromTop(72);
    const int bw = row.getWidth() / 4;
    struct Cell { const char* key; juce::String value; juce::String unit; juce::Colour col; };
    std::vector<Cell> cells {
        { "NOTE", noteName(metrics.noteNumber), "", kAccent },
        { "F0", hzStr(metrics.f0), "Hz", kText },
        { "CENTS", juce::String(metrics.centsDev, 0), "ct",
          std::fabs(metrics.centsDev) < 15.0f ? kGood
          : (std::fabs(metrics.centsDev) < 30.0f ? kWarn : kBad) },
        { "VIBRATO", juce::String(metrics.vibratoRate, 1), "Hz", kTeal },
    };

    for (int i = 0; i < 4; ++i)
    {
        auto cell = juce::Rectangle<int>(row.getX() + i * bw, row.getY(), bw - 6, row.getHeight());
        g.setColour(kPanel);
        g.fillRoundedRectangle(cell.toFloat(), 6.0f);

        g.setColour(kDim);
        g.setFont(fNum(10.0f, true));
        g.drawText(cells[(size_t) i].key, cell.reduced(8, 6).removeFromTop(13),
                   juce::Justification::centredLeft);

        g.setColour(cells[(size_t) i].col);
        g.setFont(fNum(24.0f, true));
        g.drawText(cells[(size_t) i].value, cell.reduced(8, 6).withTrimmedTop(12),
                   juce::Justification::centredLeft);
    }

    area.removeFromTop(6);

    // ---- formants + voice quality ----
    auto det = area.removeFromTop(150);
    g.setColour(kPanel);
    g.fillRoundedRectangle(det.toFloat(), 6.0f);

    auto inner = det.reduced(12, 10);
    const int colW = inner.getWidth() / 2;
    auto colA = inner.removeFromLeft(colW);
    auto colB = inner;

    auto line = [&](juce::Rectangle<int> r, int idx, const juce::String& k,
                    const juce::String& v, juce::Colour c)
    {
        const int h = 24;
        g.setColour(kDim);
        g.setFont(fNum(11.0f, false));
        g.drawText(k, juce::Rectangle<int>(r.getX(), r.getY() + idx * h, 160, h),
                   juce::Justification::centredLeft);
        g.setColour(c);
        g.setFont(fNum(13.0f, true));
        g.drawText(v, juce::Rectangle<int>(r.getX() + 160, r.getY() + idx * h,
                                           r.getWidth() - 170, h),
                   juce::Justification::centredRight);
    };

    line(colA, 0, "Formant 1", hzStr(metrics.formant1) + " Hz", kText);
    line(colA, 1, "Formant 2", hzStr(metrics.formant2) + " Hz", kText);
    line(colA, 2, "Formant 3", hzStr(metrics.formant3) + " Hz", kText);
    line(colA, 3, "Spectral tilt", juce::String(metrics.tilt, 1) + " dB/oct", kText);

    line(colB, 0, "Breathiness", juce::String(metrics.breathiness * 100.0f, 0) + " %", kText);
    line(colB, 1, "HNR", juce::String(metrics.hnr, 1) + " dB", kText);
    line(colB, 2, "Vibrato depth", juce::String(metrics.vibratoDepth, 0) + " ct", kText);
    line(colB, 3, "Centroid", hzStr(metrics.centroid) + " Hz", kText);

    area.removeFromTop(6);

    // ---- voice envelope ----
    auto envArea = area;
    g.setColour(kPanel);
    g.fillRoundedRectangle(envArea.toFloat(), 6.0f);

    g.setColour(kDim);
    g.setFont(fNum(10.0f, true));
    g.drawText("WAVEFORM ENVELOPE  (last ~2 s)", envArea.reduced(10, 6),
               juce::Justification::topLeft);

    auto ep = envArea.reduced(8, 8).withTrimmedTop(14.0f).toFloat();
    std::vector<float> envNorm;
    envNorm.reserve(envelope.size());
    for (float v : envelope) envNorm.push_back(v > 1.0f ? 1.0f : v);
    plotCurve(g, ep.toNearestInt(), envNorm, 0.0f, 1.0f, kAccent, true, 900);
}

void MixAgentAudioProcessorEditor::drawStatusTab(juce::Graphics& g, juce::Rectangle<int> area)
{
    struct Item { juce::String name; bool bad; juce::String detail; };

    std::vector<Item> items;
    items.push_back({ "Clipping", metrics.clips > 0,
                      metrics.clips > 0 ? juce::String(metrics.clips) + " samples"
                                        : "clean" });
    items.push_back({ "Plosive burst", metrics.plosive, metrics.plosive ? "detected" : "none" });
    items.push_back({ "Sibilance peak", metrics.sibilant, metrics.sibilant ? "detected" : "none" });
    items.push_back({ "Phase inverted", metrics.inverted, metrics.inverted ? "L/R out of phase" : "normal" });
    items.push_back({ "Mono compatibility",
                      metrics.monoLoss < -3.0f,
                      juce::String(metrics.monoLoss, 2) + " dB fold-down" });
    items.push_back({ "DC offset",
                      std::fabs(metrics.dcOffset) > 0.002f,
                      juce::String(metrics.dcOffset, 5) });
    items.push_back({ "Noise floor",
                      metrics.noiseFloorDb > -55.0f,
                      db1(metrics.noiseFloorDb) + " dBFS" });

    int y = area.getY();
    for (auto& it : items)
    {
        auto r = juce::Rectangle<int>(area.getX(), y, area.getWidth(), 34);
        g.setColour(kPanel);
        g.fillRoundedRectangle(r.toFloat(), 5.0f);

        g.setColour(it.bad ? kBad : kGood);
        g.fillEllipse((float) r.getX() + 12.0f, (float) r.getY() + 12.0f, 10.0f, 10.0f);

        g.setColour(kText);
        g.setFont(fUi(13.0f, false));
        g.drawText(it.name, r.withTrimmedLeft(32), juce::Justification::centredLeft);

        g.setColour(it.bad ? kBad : kDim);
        g.setFont(fNum(11.0f, false));
        g.drawText(it.detail, r.withTrimmedRight(12), juce::Justification::centredRight);

        y += 38;
    }

    y += 8;

    // ---- balance summary ----
    auto info = juce::Rectangle<int>(area.getX(), y, area.getWidth(), 96);
    g.setColour(kPanel);
    g.fillRoundedRectangle(info.toFloat(), 6.0f);

    g.setColour(kDim);
    g.setFont(fNum(10.0f, true));
    g.drawText("ENERGY SPLIT", info.reduced(12, 8).removeFromTop(14),
               juce::Justification::centredLeft);

    auto bar = info.reduced(12, 10).withTrimmedTop(20.0f);
    bar = bar.removeFromTop(16);
    const float lo = juce::jlimit(0.0f, 1.0f, metrics.lowPct);
    const float mi = juce::jlimit(0.0f, 1.0f, metrics.midPct);
    const float hi = juce::jlimit(0.0f, 1.0f, metrics.highPct);
    const float s = juce::jmax(0.0001f, lo + mi + hi);

    auto rLo = bar.toFloat();
    rLo.setWidth(rLo.getWidth() * (lo / s));
    auto rMi = bar.toFloat();
    rMi.setX(rLo.getRight());
    rMi.setWidth(bar.getWidth() * (mi / s));
    auto rHi = bar.toFloat();
    rHi.setX(rMi.getRight());
    rHi.setWidth(bar.getRight() - rMi.getRight());

    g.setColour(kViolet); g.fillRect(rLo);
    g.setColour(kAccent); g.fillRect(rMi);
    g.setColour(kTeal);   g.fillRect(rHi);

    g.setColour(kDim);
    g.setFont(fNum(11.0f, false));
    g.drawText("LOW " + juce::String((int) (lo * 100.0f + 0.5f)) + "%"
               + "    MID " + juce::String((int) (mi * 100.0f + 0.5f)) + "%"
               + "    HIGH " + juce::String((int) (hi * 100.0f + 0.5f)) + "%",
               info.reduced(12, 10).withTrimmedTop(42.0f), juce::Justification::centredLeft);
}

void MixAgentAudioProcessorEditor::drawFooter(juce::Graphics& g, juce::Rectangle<int> r)
{
    g.setColour(juce::Colour(0xff5d646d));
    g.setFont(fNum(10.0f, false));
    g.drawText("QIANLE@MU STUDIO  ·  MixAgent 2.0  -  post-fader analyser  -  8192 FFT / 31 x 1/3 oct  -  "
               + processor.instanceId.substring(0, 8)
               + "  -  agent gain " + juce::String(processor.getGain01(), 2),
               r, juce::Justification::centredLeft);
}

void MixAgentAudioProcessorEditor::resized()
{
}