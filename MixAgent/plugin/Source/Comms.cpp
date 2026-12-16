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
        o->setProperty("version", "2.0.0");
        o->setProperty("bandCount", kBandCount);
        o->setProperty("curvePoints", kCurvePoints);
        sendLine(obj);
    }

    void CommsThread::sendMetrics()
    {
        const Metrics m = processor.snapshotMetrics();
        if (!m.valid) return;

        juce::Array<juce::var> bandsArr;
        for (int i = 0; i < kBandCount; ++i)
            bandsArr.add(m.bands[(size_t) i]);

        auto obj = newObject();
        auto* o = obj.getDynamicObject();
        o->setProperty("type", "metrics");
        o->setProperty("instance", processor.instanceId);
        o->setProperty("label", processor.getLabel());

        // level / dynamics
        o->setProperty("rmsDb", m.rmsDb);
        o->setProperty("peakDb", m.peakDb);
        o->setProperty("truePeakDb", m.truePeakDb);
        o->setProperty("crest", m.crest);
        o->setProperty("plr", m.plr);
        o->setProperty("lufsM", m.lufsM);
        o->setProperty("lufsS", m.lufsS);
        o->setProperty("lufsI", m.lufsI);
        o->setProperty("lra", m.lra);
        o->setProperty("transients", m.transients);
        o->setProperty("clips", m.clips);
        o->setProperty("clipRuns", m.clipRuns);
        o->setProperty("dcOffset", m.dcOffset);
        o->setProperty("noiseFloorDb", m.noiseFloorDb);
        o->setProperty("attackMs", m.attackMs);
        o->setProperty("decayMs", m.decayMs);

        // spectrum
        o->setProperty("lowPct", m.lowPct);
        o->setProperty("midPct", m.midPct);
        o->setProperty("highPct", m.highPct);
        o->setProperty("deessDb", m.deessDb);
        o->setProperty("bands", juce::var(bandsArr));

        // timbre
        o->setProperty("centroid", m.centroid);
        o->setProperty("tilt", m.tilt);
        o->setProperty("flatness", m.flatness);

        // stereo
        o->setProperty("corr", m.corr);
        o->setProperty("width", m.width);
        o->setProperty("monoLoss", m.monoLoss);

        // pitch / voice
        o->setProperty("f0", m.f0);
        o->setProperty("noteNumber", m.noteNumber);
        o->setProperty("centsDev", m.centsDev);
        o->setProperty("vibratoRate", m.vibratoRate);
        o->setProperty("vibratoDepth", m.vibratoDepth);
        o->setProperty("formant1", m.formant1);
        o->setProperty("formant2", m.formant2);
        o->setProperty("formant3", m.formant3);
        o->setProperty("breathiness", m.breathiness);
        o->setProperty("hnr", m.hnr);

        // space / flags
        o->setProperty("drr", m.drr);
        o->setProperty("plosive", m.plosive);
        o->setProperty("sibilant", m.sibilant);
        o->setProperty("inverted", m.inverted);
        o->setProperty("clipped", m.clipped);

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

    void CommsThread::sendEnvelope()
    {
        std::vector<float> data;
        if (!processor.consumeDump(data) || data.empty())
            return;

        juce::Array<juce::var> arr;
        arr.ensureStorageAllocated((int) data.size());
        for (float v : data) arr.add(v);

        auto obj = newObject();
        auto* o = obj.getDynamicObject();
        o->setProperty("type", "envelope");
        o->setProperty("instance", processor.instanceId);
        o->setProperty("sampleRate", 500.0);
        o->setProperty("values", juce::var(arr));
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
                break;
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
            // analysis is driven here so it keeps running with the editor closed
            processor.refreshMetrics();

            if (!connected.load())
            {
                if (connect())
                {
                    sendHello();
                }
                else
                {
                    // stay responsive while offline: keep analysing, retry soon
                    for (int i = 0; i < 8 && !threadShouldExit(); ++i)
                    {
                        processor.refreshMetrics();
                        juce::Thread::sleep(100);
                    }
                    continue;
                }
            }

            sinceMetrics += 100;
            if (sinceMetrics >= 500)
            {
                sendMetrics();
                sinceMetrics = 0;
            }

            sendEnvelope();
            processIncoming();
            juce::Thread::sleep(100);
        }
    }
}