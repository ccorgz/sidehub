// Volume só do Firefox (onde toca o YouTube Music), sem mexer no volume do Mac.
// Captura o som do Firefox com um "process tap" do Core Audio (macOS 14.4+), silencia o original e toca de volta
// no volume escolhido. Em 100% nada é capturado. Se este app fechar, o som volta ao normal sozinho.
// Nada é gravado: o áudio passa só pela memória. O nível vem da extensão do DashHub por estado.json e um aviso local.
import AppKit
import CoreAudio

let PASTA = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/VolumeMusica")
let NIVEL = PASTA.appendingPathComponent("nivel.json"), ESTADO = PASTA.appendingPathComponent("estado.json")
let AVISO = Notification.Name("com.claude-alerta.volume-musica")
let ALVO = "org.mozilla.firefox"
let SISTEMA = AudioObjectID(kAudioObjectSystemObject)

func endereco(_ s: AudioObjectPropertySelector) -> AudioObjectPropertyAddress {
    AudioObjectPropertyAddress(mSelector: s, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
}
func numero(_ o: AudioObjectID, _ s: AudioObjectPropertySelector) -> UInt32 {
    var a = endereco(s), v: UInt32 = 0, n = UInt32(MemoryLayout<UInt32>.size)
    return AudioObjectGetPropertyData(o, &a, 0, nil, &n, &v) == noErr ? v : 0
}
func texto(_ o: AudioObjectID, _ s: AudioObjectPropertySelector) -> String {
    var a = endereco(s), v: Unmanaged<CFString>?, n = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    guard AudioObjectGetPropertyData(o, &a, 0, nil, &n, &v) == noErr, let v = v else { return "" }
    return v.takeRetainedValue() as String
}
func processos() -> [AudioObjectID] {
    var a = endereco(kAudioHardwarePropertyProcessObjectList), n: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(SISTEMA, &a, 0, nil, &n) == noErr, n > 0 else { return [] }
    var r = [AudioObjectID](repeating: 0, count: Int(n) / MemoryLayout<AudioObjectID>.size)
    guard AudioObjectGetPropertyData(SISTEMA, &a, 0, nil, &n, &r) == noErr else { return [] }
    return r.filter { texto($0, kAudioProcessPropertyBundleID).hasPrefix(ALVO) }.sorted()
}

final class Misturador {
    private let ganho = UnsafeMutablePointer<Float>.allocate(capacity: 3)   // [alvo, atual, pico]
    private var tap = AudioObjectID(kAudioObjectUnknown), agregado = AudioObjectID(kAudioObjectUnknown)
    private var proc: AudioDeviceIOProcID?
    private var alvos: [AudioObjectID] = [], saida = ""
    private var liberado = false, mudo = false
    private var nivel: Float = 1

    init() { ganho[0] = 1; ganho[1] = 1; ganho[2] = 0 }

    func ler() {
        let j = (try? JSONSerialization.jsonObject(with: Data(contentsOf: NIVEL))) as? [String: Any]
        nivel = Float(max(0, min(1, j?["nivel"] as? Double ?? 1)))
        ganho[0] = nivel * nivel   // curva parecida com a do ouvido: a metade da barra soa como metade
        conferir()
    }

    func conferir() {
        let quem = processos(), dev = texto(numero(SISTEMA, kAudioHardwarePropertyDefaultOutputDevice), kAudioDevicePropertyDeviceUID)
        if nivel >= 0.999 || quem.isEmpty || dev.isEmpty {
            if proc != nil { desmontar() }
            return publicar(nivel >= 0.999 ? "normal" : "sem firefox")
        }
        // Só silencia o original depois de provar que o som chega (sem permissão o macOS entrega só zeros)
        if !liberado && ganho[2] > 0.00001 { liberado = true }
        if proc == nil || quem != alvos || dev != saida || mudo != liberado {
            desmontar()
            alvos = quem; saida = dev; mudo = liberado
            if let erro = montar() { desmontar(); return publicar("erro", erro) }
        }
        let tocando = quem.contains { numero($0, kAudioProcessPropertyIsRunningOutput) == 1 }
        publicar(liberado ? "ativo" : tocando ? "sem permissao" : "esperando som")
    }

    private func montar() -> String? {
        let d = CATapDescription(stereoMixdownOfProcesses: alvos)
        d.uuid = UUID(); d.name = "Volume da Música"; d.isPrivate = true
        d.muteBehavior = mudo ? .mutedWhenTapped : .unmuted
        var e = AudioHardwareCreateProcessTap(d, &tap)
        guard e == noErr else { return "tap \(e)" }
        let conf: [String: Any] = [
            kAudioAggregateDeviceNameKey: "Volume da Música", kAudioAggregateDeviceUIDKey: "com.claude-alerta.volume-musica." + UUID().uuidString,
            kAudioAggregateDeviceMainSubDeviceKey: saida, kAudioAggregateDeviceIsPrivateKey: true,
            kAudioAggregateDeviceIsStackedKey: false, kAudioAggregateDeviceTapAutoStartKey: true,
            kAudioAggregateDeviceSubDeviceListKey: [[kAudioSubDeviceUIDKey: saida]],
            kAudioAggregateDeviceTapListKey: [[kAudioSubTapDriftCompensationKey: true, kAudioSubTapUIDKey: d.uuid.uuidString]]]
        e = AudioHardwareCreateAggregateDevice(conf as CFDictionary, &agregado)
        guard e == noErr else { return "agregado \(e)" }
        let g = ganho, toca = mudo
        g[1] = toca ? g[0] : 0
        e = AudioDeviceCreateIOProcIDWithBlock(&proc, agregado, nil) { _, entrada, _, saidas, _ in
            let ent = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: entrada)), sai = UnsafeMutableAudioBufferListPointer(saidas)
            for b in sai { if let p = b.mData { memset(p, 0, Int(b.mDataByteSize)) } }
            // o tap é a última entrada: antes dele pode vir o microfone de um fone com fio
            guard let b = ent.last, let p = b.mData?.assumingMemoryBound(to: Float.self), b.mNumberChannels > 0 else { return }
            let canais = Int(b.mNumberChannels), quadros = Int(b.mDataByteSize) / 4 / canais
            var pico: Float = g[2]
            for i in 0..<(quadros * canais) { pico = max(pico, abs(p[i])) }
            g[2] = pico
            guard toca else { return }
            let ini = g[1], passo = quadros > 0 ? (g[0] - ini) / Float(quadros) : 0   // rampa: sem estalo ao arrastar
            var canal = 0
            for s in sai {
                guard let o = s.mData?.assumingMemoryBound(to: Float.self) else { continue }
                let n = Int(s.mNumberChannels), q = min(quadros, Int(s.mDataByteSize) / 4 / max(n, 1))
                for c in 0..<n where canal + c < 2 {
                    let de = min(canal + c, canais - 1)
                    for f in 0..<q { o[f * n + c] = p[f * canais + de] * (ini + passo * Float(f)) }
                }
                canal += n
            }
            g[1] = g[0]
        }
        guard e == noErr, let pr = proc else { return "io \(e)" }
        e = AudioDeviceStart(agregado, pr)
        return e == noErr ? nil : "inicio \(e)"
    }

    func desmontar() {
        if agregado != kAudioObjectUnknown {
            if let p = proc { AudioDeviceStop(agregado, p); AudioDeviceDestroyIOProcID(agregado, p) }
            AudioHardwareDestroyAggregateDevice(agregado)
        }
        if tap != kAudioObjectUnknown { AudioHardwareDestroyProcessTap(tap) }
        proc = nil; agregado = AudioObjectID(kAudioObjectUnknown); tap = AudioObjectID(kAudioObjectUnknown); alvos = []
    }

    private var ultimo = ""
    private func publicar(_ estado: String, _ detalhe: String = "") {
        let s = estado + detalhe + String(nivel)
        if s == ultimo { return }
        ultimo = s
        let d = try? JSONSerialization.data(withJSONObject: ["estado": estado, "detalhe": detalhe, "nivel": Double(nivel), "pid": Int(getpid())])
        try? d?.write(to: ESTADO, options: .atomic)
    }
}

final class App: NSObject, NSApplicationDelegate {
    let m = Misturador()
    var sinais: [DispatchSourceSignal] = []
    func applicationDidFinishLaunching(_ n: Notification) {
        try? FileManager.default.createDirectory(at: PASTA, withIntermediateDirectories: true)
        DistributedNotificationCenter.default().addObserver(self, selector: #selector(mudou), name: AVISO, object: nil, suspensionBehavior: .deliverImmediately)
        for s in [kAudioHardwarePropertyDefaultOutputDevice, kAudioHardwarePropertyProcessObjectList] {
            var a = endereco(s)
            AudioObjectAddPropertyListenerBlock(SISTEMA, &a, .main) { [weak self] _, _ in self?.m.conferir() }
        }
        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.m.conferir() }
        for s in [SIGTERM, SIGINT] {
            signal(s, SIG_IGN)
            let f = DispatchSource.makeSignalSource(signal: s, queue: .main)
            f.setEventHandler { NSApp.terminate(nil) }
            f.resume(); sinais.append(f)
        }
        m.ler()
    }
    @objc func mudou() { m.ler() }
    func applicationWillTerminate(_ n: Notification) { m.desmontar() }
}

let app = NSApplication.shared, delegado = App()
app.delegate = delegado
app.setActivationPolicy(.accessory)
app.run()
