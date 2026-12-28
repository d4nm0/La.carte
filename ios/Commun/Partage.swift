import ActivityKit
import Foundation

let GROUPE = "group.org.tousco.lacarte"

/// Guidage affiché sur l'écran verrouillé et dans la Dynamic Island.
struct GuidageAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var distance: String
        var consigne: String
        var arrivee: String
    }
    var destination: String
}

struct Station: Identifiable {
    let id: String, prix: Double, nom: String, ville: String, lat: Double, lon: Double, metres: Double
    var distance: String { metres < 950 ? "\(Int(metres / 50) * 50) m" : String(format: "%.1f km", metres / 1000).replacingOccurrences(of: ".", with: ",") }
    var prixTexte: String { String(format: "%.3f €", prix).replacingOccurrences(of: ".", with: ",") }
    var lien: URL { Lien.vers([("aller", "\(lat),\(lon)"), ("nom", nom)]) }
}

enum Lien {
    static func vers(_ q: [(String, String)]) -> URL {
        var c = URLComponents(); c.scheme = "lacarte"; c.host = "carte"
        c.queryItems = q.map { URLQueryItem(name: $0.0, value: $0.1) }
        return c.url!
    }
}

/// Maison et le carburant choisi, confiés par la page. Tout reste sur le téléphone.
struct Reglages {
    static let carburants = ["gazole", "e10", "sp95", "sp98", "e85", "gplc"]
    var maison: (lat: Double, lon: Double)?
    var fuel = "gazole", fuelNom = "Gazole"
    var noms: [[Any]] = []

    init(_ t: String?) {
        guard let d = t?.data(using: .utf8), let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return }
        if let m = o["maison"] as? [String: Any], let a = m["lat"] as? Double, let b = m["lon"] as? Double { maison = (a, b) }
        if let f = o["fuel"] as? String, Self.carburants.contains(f) { fuel = f; fuelNom = o["fuelN"] as? String ?? f }
        noms = o["noms"] as? [[Any]] ?? []
    }
    static func lus() -> Reglages { Reglages(UserDefaults(suiteName: GROUPE)?.string(forKey: "page")) }
}

enum Prix {
    static let rayon = 15

    static func adresse(_ r: Reglages) -> URL? {
        guard let m = r.maison else { return nil }
        var c = URLComponents(string: "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/prix-des-carburants-en-france-flux-instantane-v2/records")!
        c.queryItems = [
            URLQueryItem(name: "where", value: "within_distance(geom, geom'POINT(\(m.lon) \(m.lat))', \(rayon)km) and \(r.fuel)_prix is not null"),
            URLQueryItem(name: "order_by", value: "\(r.fuel)_prix"), URLQueryItem(name: "limit", value: "40"),
            URLQueryItem(name: "select", value: "id,adresse,ville,geom,\(r.fuel)_prix,\(r.fuel)_maj")]
        return c.url
    }

    static func lit(_ r: Reglages) async throws -> [Station] {
        guard let u = adresse(r) else { return [] }
        var q = URLRequest(url: u); q.timeoutInterval = 12
        let (d, rep) = try await URLSession.shared.data(for: q)
        guard (rep as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        return stations(d, r)
    }

    /// De la moins chère à la plus chère ; un prix de plus de dix jours n'est pas montré.
    static func stations(_ d: Data, _ r: Reglages, maintenant: Date = Date()) -> [Station] {
        guard let m = r.maison, let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let L = o["results"] as? [[String: Any]] else { return [] }
        let iso = ISO8601DateFormatter()
        return L.compactMap { s -> Station? in
            guard let g = s["geom"] as? [String: Any], let a = g["lat"] as? Double, let b = g["lon"] as? Double,
                  let prix = s["\(r.fuel)_prix"] as? Double, prix > 0,
                  let maj = iso.date(from: s["\(r.fuel)_maj"] as? String ?? ""), maintenant.timeIntervalSince(maj) < 10 * 86400 else { return nil }
            let id = s["id"].map { "\($0)" } ?? "\(a),\(b)"
            var nom = "", pres = 350.0
            for n in r.noms where n.count >= 3 {
                guard let x = n[0] as? Double, let y = n[1] as? Double, let t = n[2] as? String else { continue }
                let ref = n.count > 3 ? n[3] as? String ?? "" : ""
                if ref == id { nom = t; break }
                if ref.isEmpty { let e = metres(a, b, x, y); if e < pres { pres = e; nom = t } }
            }
            if nom.isEmpty { nom = (s["adresse"] as? String ?? "Station").trimmingCharacters(in: .whitespaces).lowercased(); nom = nom.prefix(1).uppercased() + nom.dropFirst() }
            return Station(id: id, prix: prix, nom: nom, ville: commune(s["ville"] as? String ?? ""), lat: a, lon: b, metres: metres(m.lat, m.lon, a, b))
        }.sorted { ($0.prix, $0.metres) < ($1.prix, $1.metres) }
    }

    static func metres(_ a: Double, _ b: Double, _ x: Double, _ y: Double) -> Double { hypot((a - x) * 111320, (b - y) * 111320 * cos(a * .pi / 180)) }

    private static let petits: Set = ["sur", "sous", "en", "de", "du", "des", "la", "le", "les", "et", "lès", "aux", "au", "à"]
    /// SAINT-MAURICE-SUR-FESSARD devient Saint-Maurice-sur-Fessard.
    static func commune(_ v: String) -> String {
        var sortie = "", mot = "", premier = true
        func pose() { if mot.isEmpty { return }; sortie += !premier && petits.contains(mot) ? mot : mot.prefix(1).uppercased() + mot.dropFirst(); premier = false; mot = "" }
        for c in v.trimmingCharacters(in: .whitespaces).lowercased() { if c.isLetter { mot.append(c) } else { pose(); sortie.append(c) } }
        pose(); return sortie
    }
}
