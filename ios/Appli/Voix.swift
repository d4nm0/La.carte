import AVFoundation

/// Voix du téléphone. Baisse la musique le temps de l'annonce.
final class Voix: NSObject, AVSpeechSynthesizerDelegate {
    private let moteur = AVSpeechSynthesizer()
    private var apres: (() -> Void)?
    private(set) var dites: [String] = []

    override init() { super.init(); moteur.delegate = self }

    /// La langue est celle du texte, donnée par la page : « fr » ou « en ».
    func dit(_ texte: String, langue: String = "") {
        let l = langue.isEmpty ? Langue.code : langue
        dites.append(texte); journal("voix : \(texte) (\(l))")
        let son = AVAudioSession.sharedInstance()
        try? son.setCategory(.playback, mode: .voicePrompt, options: [.duckOthers, .interruptSpokenAudioAndMixWithOthers])
        try? son.setActive(true)
        if moteur.isSpeaking { moteur.stopSpeaking(at: .immediate) }
        let u = AVSpeechUtterance(string: l == "fr" ? Self.lisible(texte) : texte)
        u.voice = Self.voix(l)
        moteur.speak(u)
    }

    func tais() { moteur.stopSpeaking(at: .immediate); fini() }

    /// Lance la suite quand l'annonce est terminée, ou après 10 s au plus tard.
    func ensuite(_ f: @escaping () -> Void) {
        apres = f
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { [weak self] in if self?.moteur.isSpeaking == false { self?.fini() } }
        DispatchQueue.main.asyncAfter(deadline: .now() + 10) { [weak self] in self?.fini() }
    }

    /// D 943 se lit « départementale 943 ».
    static func lisible(_ t: String) -> String {
        t.replacingOccurrences(of: #"\bD ?(\d)"#, with: "départementale $1", options: .regularExpression)
            .replacingOccurrences(of: #"\bN ?(\d)"#, with: "nationale $1", options: .regularExpression)
    }

    /// La meilleure voix téléchargée pour cette langue, sinon celle du téléphone ; avec l'accent du téléphone s'il parle déjà cette langue.
    static func voix(_ l: String) -> AVSpeechSynthesisVoice? {
        for r in [Langue.voix(l), l == "fr" ? "fr-FR" : "en-GB", l == "fr" ? "fr-CA" : "en-US"] {
            if let v = AVSpeechSynthesisVoice.speechVoices().filter({ $0.language == r && $0.quality != .default }).max(by: { $0.quality.rawValue < $1.quality.rawValue }) ?? AVSpeechSynthesisVoice(language: r) { return v }
        }
        return nil
    }

    private func fini() {
        guard !moteur.isSpeaking else { return }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        if let f = apres { apres = nil; f() }
    }

    func speechSynthesizer(_ s: AVSpeechSynthesizer, didFinish u: AVSpeechUtterance) { DispatchQueue.main.async { self.fini() } }
}
