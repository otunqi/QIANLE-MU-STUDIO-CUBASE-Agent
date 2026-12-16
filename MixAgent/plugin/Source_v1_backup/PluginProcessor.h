#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include "Analyzer.h"
#include "Comms.h"

// MixAgent：挂在每条轨推子后的分析代理。
// 干声直通，采集信号交后台分析；通过本地守护进程与代理双向通信，
// 代理判断后经指令回写（当前期：Rider 增益 / 标签；EQ、压缩留扩展位）。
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

    // ---- 通信侧接口 ----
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
