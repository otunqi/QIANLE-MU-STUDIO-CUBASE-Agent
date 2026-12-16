#pragma once
#include <juce_core/juce_core.h>

class MixAgentAudioProcessor;

namespace ma
{
    // 后台通信线程：连本地守护进程，断线自动重连；上报指标，接收指令。
    // 绝不跑在实时音频线程上。
    class CommsThread : public juce::Thread
    {
    public:
        explicit CommsThread(MixAgentAudioProcessor& owner);
        ~CommsThread() override;

        void run() override;
        bool isConnected() const { return connected.load(); }

    private:
        MixAgentAudioProcessor& processor;
        std::unique_ptr<juce::StreamingSocket> socket;
        std::atomic<bool> connected{ false };
        juce::String recvBuffer;

        void closeSocket();
        bool connect();
        void sendLine(const juce::var& object);
        void sendHello();
        void sendMetrics();
        void sendEnvelope();
        void sendAck(const juce::String& cmdId, bool ok, const juce::String& detail);
        void processIncoming();
    };
}
