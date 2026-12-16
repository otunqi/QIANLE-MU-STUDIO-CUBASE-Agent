#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <array>
#include <vector>
#include "Analyzer.h"
#include "protocol.h"

class MixAgentAudioProcessor;

class MixAgentAudioProcessorEditor : public juce::AudioProcessorEditor,
                                     private juce::Timer
{
public:
    explicit MixAgentAudioProcessorEditor(MixAgentAudioProcessor&);
    ~MixAgentAudioProcessorEditor() override;

    void paint(juce::Graphics&) override;
    void resized() override;
    void mouseDown(const juce::MouseEvent&) override;

private:
    void timerCallback() override;

    void drawHeader(juce::Graphics&, juce::Rectangle<int>);
    void drawTabBar(juce::Graphics&, juce::Rectangle<int>);
    void drawSpectrumTab(juce::Graphics&, juce::Rectangle<int>);
    void drawDynamicsTab(juce::Graphics&, juce::Rectangle<int>);
    void drawVoiceTab(juce::Graphics&, juce::Rectangle<int>);
    void drawStatusTab(juce::Graphics&, juce::Rectangle<int>);
    void drawFooter(juce::Graphics&, juce::Rectangle<int>);

    void plotCurve(juce::Graphics& g, juce::Rectangle<int> area,
                   const std::vector<float>& data,
                   float lo, float hi,
                   juce::Colour colour, bool fill, int maxPoints);

    MixAgentAudioProcessor& processor;
    ma::Metrics metrics;
    bool connected = false;
    int  tab = 0;

    std::array<float, ma::kCurvePoints> dispCurve{};
    std::array<float, ma::kBandCount>   dispBands{};
    bool primed = false;

    std::vector<std::array<float, ma::kBandCount>> spectro;
    std::vector<float> pitchHist, levelHist, envelope;

    juce::Rectangle<int> tabRects[4];

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MixAgentAudioProcessorEditor)
};