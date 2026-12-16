#include "Comms.h"
#include "PluginProcessor.h"
#include "Analyzer.h"
#include "protocol.h"

namespace ma
{
    static juce::var newObject()
    {
        return juce::var(new juce::DynamicObject());
    }

    CommsThread::CommsThread(MixAgentAudioProcessor& owner)
        : Thread("MixAgentComms"), processor(owner)
    {
    }

    CommsThread::~CommsThread()
    {
        closeSocket();
        stopThread(500);
    }

    void CommsThread::closeSocket()
    {
        connected.store(false);
        if (socket)
            socket->close();
    }

    bool CommsThread::connect()
    {
        socket = std::make_unique<juce::StreamingSocket>();
        if (!socket->connect(kDaemonHost, kDaemonPort, 2000))
        {
            closeSocket();
            return false;
        }
        connected.store(true);
        return true;
    }

    void CommsThread::sendLine(const juce::var& object)
    {
        if (!connected.load() || !socket) return;
        const auto text  = juce::JSON::toString(object, true) + "\n";
        const auto utf8  = text.toUTF8();
        const int total  = (int) text.getNumBytesAsUTF8();
        const uint8_t* p = reinterpret_cast<const uint8_t*>(utf8.getAddress());
        int written = 0;
        while (written < total && !threadShouldExit())
        {
            const int n = socket->write(p + written, total - written);
            if (n <= 0) { closeSocket(); return; }
            written += n;
        }
    }

    void CommsThread::sendHello()
    {
        auto obj = newObject();
        auto* o = obj.getDynamicObject();
        o->setProperty("type", "hello");
        o->setProperty("instance", processor.instanceId);
        o->setProperty("label", processor.getLabel());
        o->setProperty("channels", processor.getActiveChannels());
        o->setProperty("sampleRate", processor.getSampleRate());
        o->setProperty("plugin", "MixAgent");
        o->setProperty("version", "1.0.0");
        sendLine(obj);
    }

    void CommsThread::sendMetrics()
    {
        const Metrics m = processor.snapshotMetrics();
        if (!m.valid) return;

        auto bandsVar = newObject();
        for (int i = 0; i < kBandCount; ++i)
            bandsVar.getDynamicObject()->setProperty(bandName(i), m.bands[i]);

        auto obj = newObject();
        auto* o = obj.getDynamicObject();
        o->setProperty("type", "metrics");
        o->setProperty("instance", processor.instanceId);
        o->setProperty("label", processor.getLabel());
        o->setProperty("rmsDb", m.rmsDb);
        o->setProperty("peakDb", m.peakDb);
        o->setProperty("crest", m.crest);
        o->setProperty("corr", m.corr);
        o->setProperty("deessDb", m.deessDb);
        o->setProperty("bands", bandsVar);
        sendLine(obj);
    }

    void CommsThread::sendAck(const juce::String& cmdId, bool ok, const juce::String& detail)
    {
        auto obj = newObject();
        auto* o = obj.getDynamicObject();
        o->setProperty("type", "ack");
        o->setProperty("instance", processor.instanceId);
        o->setProperty("commandId", cmdId);
        o->setProperty("ok", ok);
        o->setProperty("detail", detail);
        sendLine(obj);
    }

    void CommsThread::processIncoming()
    {
        if (!socket) return;
        char buf[2048];
        while (!threadShouldExit())
        {
            const int n = socket->read(buf, sizeof(buf), false);
            if (n > 0)
            {
                recvBuffer += juce::String::fromUTF8(buf, n);
            }
            else if (n == 0)
            {
                break; // 非阻塞：暂时没数据
            }
            else
            {
                closeSocket();
                return;
            }
        }

        while (recvBuffer.containsChar('\n'))
        {
            const int nl = recvBuffer.indexOfChar('\n');
            const auto line = recvBuffer.substring(0, nl).trim();
            recvBuffer = recvBuffer.substring(nl + 1);
            if (line.isEmpty()) continue;

            auto parsed = juce::JSON::fromString(line);
            if (!parsed.isObject()) continue;

            const auto type = parsed.getProperty("type", "").toString();
            if (type == "command")
            {
                const auto cmdId   = parsed.getProperty("commandId", "").toString();
                const auto cmd     = parsed.getProperty("command", "").toString();
                const auto payload = parsed.getProperty("payload", juce::var());
                juce::String detail;
                const bool ok = processor.applyCommand(cmdId, cmd, payload, detail);
                sendAck(cmdId, ok, detail);
            }
        }
    }

    void CommsThread::run()
    {
        int sinceMetrics = 1000;

        while (!threadShouldExit())
        {
            if (!connected.load())
            {
                if (connect())
                    sendHello();
                else
                    juce::Thread::sleep(2000);
                continue;
            }

            sinceMetrics += 100;
            if (sinceMetrics >= 500)
            {
                sendMetrics();
                sinceMetrics = 0;
            }

            processIncoming();
            juce::Thread::sleep(100);
        }
    }
}
