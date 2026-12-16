#include <juce_audio_processors/juce_audio_processors.h>
#include <cmath>

// Template processor. Replace the DSP section with the reconstructed algorithm.
class MyPluginAudioProcessor : public juce::AudioProcessor
{
public:
    MyPluginAudioProcessor()
        : juce::AudioProcessor (BusesProperties().withInput ("In", juce::AudioChannelSet::stereo(), true)
                                                    .withOutput ("Out", juce::AudioChannelSet::stereo(), true)),
          apvts (*this, nullptr, "PARAMS", createLayout())
    {
    }

    static juce::AudioProcessorValueTreeState::ParameterLayout createLayout()
    {
        juce::AudioProcessorValueTreeState::ParameterLayout layout;
        layout.add (std::make_unique<juce::AudioParameterFloat> ("gain", "Gain",
                    juce::NormalisableRange<float> (-24.0f, 12.0f, 0.01f), 0.0f));
        return layout;
    }

    void prepareToPlay (double sr, int) override { currentSampleRate = sr; resetState(); }

    void releaseResources() override {}

    void resetState() { for (auto& s : state) s = 0.0f; }

    void processBlock (juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) override
    {
        juce::ScopedNoDenormals noDenormals;
        const float g = juce::Decibels::decibelsToGain (apvts.getRawParameterValue ("gain")->load());

        for (int ch = 0; ch < buffer.getNumChannels(); ++ch)
        {
            auto* d = buffer.getWritePointer (ch);
            float& s = state[(size_t) juce::jmin (ch, (int) state.size() - 1)];
            for (int i = 0; i < buffer.getNumSamples(); ++i)
            {
                s = d[i] * g;                       // placeholder: replace with real DSP
                d[i] = s;
            }
        }
    }

    juce::AudioProcessorEditor* createEditor() override { return new juce::GenericAudioProcessorEditor (*this); }
    bool hasEditor() const override { return true; }
    const juce::String getName() const override { return "MyPlugin"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 0.0; }
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram (int) override {}
    const juce::String getProgramName (int) override { return "Default"; }
    void changeProgramName (int, const juce::String&) override {}
    void getStateInformation (juce::MemoryBlock& destData) override
    {
        copyXmlToBinary (*apvts.copyState().createXml(), destData);
    }
    void setStateInformation (const void* data, int sizeInBytes) override
    {
        if (auto xml = getXmlFromBinary (data, sizeInBytes)) apvts.replaceState (juce::ValueTree::fromXml (*xml));
    }
    bool isBusesLayoutSupported (const BusesLayout& layouts) const override
    {
        return layouts.getMainOutputChannelSet() == juce::AudioChannelSet::stereo()
            && layouts.getMainInputChannelSet()  == juce::AudioChannelSet::stereo();
    }

private:
    juce::AudioProcessorValueTreeState apvts;
    std::array<float, 2> state { 0.0f, 0.0f };
    double currentSampleRate = 44100.0;
};

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new MyPluginAudioProcessor();
}
