#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include "Analyzer.h"

class MixAgentAudioProcessor;

class MixAgentAudioProcessorEditor : public juce::AudioProcessorEditor, private juce::Timer
{
public:
    explicit MixAgentAudioProcessorEditor(MixAgentAudioProcessor&);
    ~MixAgentAudioProcessorEditor() override;

    void paint(juce::Graphics&) override;
    void resized() override;

private:
    void timerCallback() override;

    MixAgentAudioProcessor& processor;
    ma::Metrics metrics;
    bool connected = false;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MixAgentAudioProcessorEditor)
};
