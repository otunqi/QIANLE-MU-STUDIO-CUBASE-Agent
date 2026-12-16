#include "PluginProcessor.h"
#include "PluginEditor.h"

juce::AudioProcessorValueTreeState::ParameterLayout MixAgentAudioProcessor::createLayout()
{
    juce::AudioProcessorValueTreeState::ParameterLayout layout;
    layout.add(std::make_unique<juce::AudioParameterFloat>(
        "gain", "Agent Gain", juce::NormalisableRange<float>(0.0f, 1.5f, 0.001f), 1.0f));
    layout.add(std::make_unique<juce::AudioParameterBool>(
        "analysis", "Analysis On", true));
    return layout;
}

MixAgentAudioProcessor::MixAgentAudioProcessor()
    : AudioProcessor(BusesProperties()
                         .withInput("Input", juce::AudioChannelSet::stereo(), true)
                         .withOutput("Output", juce::AudioChannelSet::stereo(), true)),
      apvts(*this, nullptr, "PARAMS", createLayout())
{
    instanceId = juce::Uuid().toString();
    label      = instanceId.substring(0, 8);

    if (auto* g = apvts.getRawParameterValue("gain"))
        gainRaw.store(g->load());

    comms = std::make_unique<ma::CommsThread>(*this);
    comms->startThread();
}

MixAgentAudioProcessor::~MixAgentAudioProcessor()
{
    comms.reset();
}

void MixAgentAudioProcessor::prepareToPlay(double sampleRate, int /*samplesPerBlock*/)
{
    analyzer.prepare(sampleRate, static_cast<int>(getTotalNumOutputChannels()));
    latestMetrics = ma::Metrics{};
}

void MixAgentAudioProcessor::releaseResources()
{
}

void MixAgentAudioProcessor::processBlock(juce::AudioBuffer<float>& buffer,
                                           juce::MidiBuffer& /*midi*/)
{
    juce::ScopedNoDenormals noDenormals;
    const int numSamples = buffer.getNumSamples();
    if (numSamples <= 0) return;

    const float g = gainRaw.load();
    if (g != 1.0f)
        buffer.applyGain(g);

    analyzer.push(buffer);
}

juce::String MixAgentAudioProcessor::getLabel()
{
    juce::ScopedLock sl(labelLock);
    return label;
}

void MixAgentAudioProcessor::setLabel(const juce::String& newLabel)
{
    juce::ScopedLock sl(labelLock);
    label = newLabel.trim();
    if (label.isEmpty())
        label = instanceId.substring(0, 8);
}

ma::Metrics MixAgentAudioProcessor::snapshotMetrics()
{
    juce::ScopedLock sl(metricsLock);
    return latestMetrics;
}

void MixAgentAudioProcessor::refreshMetrics()
{
    const auto m = analyzer.compute();
    juce::ScopedLock sl(metricsLock);
    latestMetrics = m;
}

bool MixAgentAudioProcessor::applyCommand(const juce::String& /*cmdId*/, const juce::String& cmd,
                                          const juce::var& payload, juce::String& detail)
{
    if (cmd == "set_gain")
    {
        const float v = juce::jlimit(0.0f, 1.5f,
                                     (float) payload.getProperty("value", 1.0));
        gainRaw.store(v);
        if (auto* g = apvts.getRawParameterValue("gain"))
            g->store(v);
        detail = juce::String("gain=") + juce::String(v, 2);
        return true;
    }

    if (cmd == "set_label")
    {
        const auto v = payload.getProperty("value", "").toString();
        setLabel(v);
        detail = "label=" + getLabel();
        return true;
    }

    if (cmd == "snapshot_ref")
    {
        takeReference();
        detail = "reference captured";
        return true;
    }

    if (cmd == "reset_integrated")
    {
        resetIntegrated();
        detail = "integrated loudness reset";
        return true;
    }

    if (cmd == "dump_envelope")
    {
        requestDump();
        detail = "envelope queued";
        return true;
    }

    if (cmd == "ping")
    {
        detail = "pong";
        return true;
    }

    detail = "unknown command: " + cmd;
    return false;
}

void MixAgentAudioProcessor::takeReference()
{
    analyzer.takeReference();
}

bool MixAgentAudioProcessor::commsConnected() const
{
    return comms && comms->isConnected();
}

float MixAgentAudioProcessor::getGain01() const
{
    return gainRaw.load();
}

void MixAgentAudioProcessor::getStateInformation(juce::MemoryBlock& destData)
{
    auto state = apvts.copyState();
    state.setProperty("label", getLabel(), nullptr);
    if (auto xml = state.createXml())
        copyXmlToBinary(*xml, destData);
}

void MixAgentAudioProcessor::setStateInformation(const void* data, int sizeInBytes)
{
    if (auto xml = getXmlFromBinary(data, sizeInBytes))
    {
        auto tree = juce::ValueTree::fromXml(*xml);
        if (tree.isValid())
        {
            apvts.replaceState(tree);
            if (tree.hasProperty("label"))
                setLabel(tree.getProperty("label", ""));
            if (auto* g = apvts.getRawParameterValue("gain"))
                gainRaw.store(g->load());
        }
    }
}

juce::AudioProcessorEditor* MixAgentAudioProcessor::createEditor()
{
    return new MixAgentAudioProcessorEditor(*this);
}

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new MixAgentAudioProcessor();
}
