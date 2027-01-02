import Foundation

/// Français ou anglais. La page dit quelle langue elle affiche (celle du téléphone, ou celle choisie dans Réglages) ;
/// avant son premier message, le téléphone décide : français s'il est en français, anglais pour tous les autres.
enum Langue {
    private static var garde: UserDefaults? { UserDefaults(suiteName: GROUPE) }
    private static var telephone: String { Locale.preferredLanguages.first ?? "fr-FR" }
    static var code: String { garde?.string(forKey: "langue") ?? (telephone.hasPrefix("fr") ? "fr" : "en") }
    static var anglais: Bool { code == "en" }

    /// Vrai si la langue a changé.
    static func note(_ l: String) -> Bool {
        guard l == "fr" || l == "en" else { return false }
        let avant = code
        garde?.set(l, forKey: "langue")
        return avant != l
    }

    /// Garde l'accent du téléphone quand il parle déjà cette langue : un Américain n'entend pas une voix de Londres.
    static func voix(_ l: String) -> String { telephone.hasPrefix(l + "-") ? telephone : l == "fr" ? "fr-FR" : "en-GB" }
}

/// Le texte dans la langue de La Carte.
func mot(_ fr: String, _ en: String) -> String { Langue.anglais ? en : fr }

/// Nombre avec la virgule française ou le point anglais.
func nombre(_ x: Double, _ n: Int) -> String { let t = String(format: "%.\(n)f", x); return Langue.anglais ? t : t.replacingOccurrences(of: ".", with: ",") }
