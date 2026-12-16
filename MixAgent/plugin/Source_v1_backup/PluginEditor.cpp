#include "PluginEditor.h"
#include "PluginProcessor.h"
#include "Analyzer.h"
#include "protocol.h"

MixAgentAudioProcessorEditor::MixAgentAudioProcessorEditor(MixAgentAudioProcessor& p)
    : AudioProcessorEditor(&p), processor(p)
{
    setSize(440, 280);
    startTimer(100);
}

MixAgentAudioProcessorEditor::~MixAgentAudioProcessorEditor()
{
    stopTimer();
}

void MixAgentAudioProcessorEditor::timerCallback()
{
    processor.refreshMetrics();
    metrics   = processor.snapshotMetrics();
    connected = processor.commsConnected();
    repaint();
}

static float dbFrac(float db)
{
    return juce::jlimit(0.0f, 1.0f, (db + 60.0f) / 60.0f);
}

void MixAgentAudioProcessorEditor::paint(juce::Graphics& g)
{
    g.fillAll(juce::Colour(0xff1b1c1f));

    auto bounds = getLocalBounds().reduced(14);

    // 顶部：连接状态 + 标签
    auto top = bounds.removeFromTop(28);
    g.setColour(connected ? juce::Colour(0xff4cd97b) : juce::Colour(0xffe05555));
    g.fillEllipse(top.getX(), top.getY() + 7, 14, 14);

    g.setColour(juce::Colour(0xfff2f2f2));
    g.setFont(juce::Font(18.0f, juce::Font::bold));
    g.drawText(processor.getLabel(), top.withX(top.getX() + 24),
               juce::Justification::left);

    g.setColour(juce::Colour(0xff9a9da3));
    g.setFont(juce::Font(11.0f));
    g.drawText(connected ? "daemon connected" : "daemon offline",
               top, juce::Justification::right);

    // 指标行
    auto stat = bounds.removeFromTop(54);
    g.setColour(juce::Colour(0xffe8e8e8));
    g.setFont(juce::Font(14.0f));
    const juce::String statLine =
        "RMS " + juce::String(metrics.rmsDb, 1) + " dB"
        + "   Peak " + juce::String(metrics.peakDb, 1) + " dB"
        + "   Crest " + juce::String(metrics.crest, 1)
        + "   Corr " + juce::String(metrics.corr, 2)
        + "   Deess " + juce::String(metrics.deessDb, 1) + " dB";
    g.drawText(statLine, stat.withTop(stat.getY() + 6), juce::Justification::left);

    g.setColour(juce::Colour(0xff9a9da3));
    g.setFont(juce::Font(11.0f));
    g.drawText("Agent Gain " + juce::String(processor.getGain01(), 2)
               + "    Instance " + processor.instanceId.substring(0, 8),
               stat.withTop(stat.getY() + 28), juce::Justification::left);

    // 频段条
    auto bars = bounds.removeFromTop(120).reduced(0, 8);
    const int n = ma::kBandCount;
    const int gap = 10;
    const float bw = (bars.getWidth() - gap * (n - 1)) / (float) n;

    for (int i = 0; i < n; ++i)
    {
        auto bar = juce::Rectangle<int>((int) (bars.getX() + i * (bw + gap)),
                                        bars.getY(), (int) bw, bars.getHeight() - 16);
        const float frac = dbFrac(metrics.bands[i]);

        g.setColour(juce::Colour(0xff2c2e33));
        g.fillRoundedRectangle(bar.toFloat(), 4.0f);

        const int h = (int) (bar.getHeight() * frac);
        g.setColour(juce::Colour(0xff5aa9e6));
        g.fillRoundedRectangle(bar.removeFromBottom(h).toFloat(), 4.0f);

        g.setColour(juce::Colour(0xff9a9da3));
        g.setFont(juce::Font(10.0f));
        g.drawText(ma::bandName(i), bar.withTop(bars.getBottom() - 14),
                   juce::Justification::centred);
    }

    g.setColour(juce::Colour(0xff6b6e75));
    g.setFont(juce::Font(10.0f));
    g.drawText("MixAgent v1.0  -  推子后挂接，信号直通，分析结果经本地 daemon 上报代理",
               bounds, juce::Justification::bottomLeft);
}

void MixAgentAudioProcessorEditor::resized()
{
}
