import AVFoundation

/// Voix du téléphone. Baisse la musique le temps de l'annonce.
final class Voix: NSObject, AVSpeechSynthesizerDelegate {
    private let moteur = AVSpeechSynthesizer()
    private var apres: (() -> Void)?
    private(set) var dites: [String] = []

    override init() { super.init(); moteur.delegate = self }

    func dit(_ texte: String) {
        dites.append(texte); journal("voix : \(texte)")
        let son = AVAudioSession.sharedInstance()
        try? son.setCategory(.playback, mode: .voicePrompt, options: [.duckOthers, .interruptSpokenAudioAndMixWithOthers])
        try? son.setActive(true)
        if moteur.isSpeaking { moteur.stopSpeaking(at: .immediate) }
        let u = AVSpeechUtterance(string: Self.lisible(texte))
        u.voice = Self.voix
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

    /// La meilleure voix française installée.
    private static var voix: AVSpeechSynthesisVoice? {
        AVSpeechSynthesisVoice.speechVoices().filter { $0.language == "fr-FR" }.max { $0.quality.rawValue < $1.quality.rawValue } ?? AVSpeechSynthesisVoice(language: "fr-FR")
    }

    private func fini() {
        guard !moteur.isSpeaking else { return }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        if let f = apres { apres = nil; f() }
    }

    func speechSynthesizer(_ s: AVSpeechSynthesizer, didFinish u: AVSpeechUtterance) { DispatchQueue.main.async { self.fini() } }
}
