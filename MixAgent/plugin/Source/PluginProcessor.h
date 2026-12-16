#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include "Analyzer.h"
#include "Comms.h"

// MixAgent: post-fader analysis agent on every track.
// Audio passes through untouched; metrics go to the local daemon, which the
// assistant reads to make mix decisions and drive Cubase through the bridge.
class MixAgentAudioProcessor : public juce::AudioProcessor
{
public:
    MixAgentAudioProcessor();
    ~MixAgentAudioProcessor() override;

    void prepareToPlay(double sampleRate, int samplesPerBlock) override;
    void releaseResources() override;
    void processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer& midi) override;

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }

    const juce::String getName() const override { return "MixAgent"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 0.0; }

    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return {}; }
    void changeProgramName(int, const juce::String&) override {}

    void getStateInformation(juce::MemoryBlock& destData) override;
    void setStateInformation(const void* data, int sizeInBytes) override;

    // ---- comms surface ----
    juce::String instanceId;

    juce::String getLabel();
    void setLabel(const juce::String& newLabel);
    int getActiveChannels() const { return static_cast<int>(getTotalNumOutputChannels()); }

    ma::Metrics snapshotMetrics();
    void refreshMetrics();
    bool applyCommand(const juce::String& cmdId, const juce::String& cmd,
                      const juce::var& payload, juce::String& detail);
    bool commsConnected() const;
    float getGain01() const;

    // ---- analysis history for the editor / daemon ----
    void copySpectrogram(std::vector<std::array<float, ma::kBandCount>>& out) { analyzer.getSpectrogram(out); }
    void copyPitchHistory(std::vector<float>& out) { analyzer.getPitchHistory(out); }
    void copyLevelHistory(std::vector<float>& out) { analyzer.getLevelHistory(out); }
    void copyEnvelope(std::vector<float>& out) { analyzer.getEnvelope(out); }

    void takeReference();
    ma::Metrics referenceMetrics() { return analyzer.referenceMetrics(); }
    bool hasReference() { return analyzer.hasReference(); }
    void resetIntegrated() { analyzer.resetIntegrated(); }

    // envelope dump for cross-track delay measurement
    bool consumeDump(std::vector<float>& out)
    {
        juce::ScopedLock sl(dumpLock);
        if (!dumpReady) return false;
        out = dumpBuf;
        dumpReady = false;
        return true;
    }

private:
    void requestDump()
    {
        std::vector<float> tmp;
        copyEnvelope(tmp);
        juce::ScopedLock sl(dumpLock);
        dumpBuf = std::move(tmp);
        dumpReady = true;
    }

    juce::CriticalSection dumpLock;
    std::vector<float> dumpBuf;
    bool dumpReady = false;

private:
    static juce::AudioProcessorValueTreeState::ParameterLayout createLayout();

    juce::AudioProcessorValueTreeState apvts;
    ma::Analyzer analyzer;
    std::unique_ptr<ma::CommsThread> comms;

    juce::CriticalSection metricsLock;
    ma::Metrics latestMetrics;

    juce::CriticalSection labelLock;
    juce::String label;

    std::atomic<float> gainRaw{ 1.0f };

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MixAgentAudioProcessor)
};