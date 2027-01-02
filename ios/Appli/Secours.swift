import Foundation

/// Le trajet en cours, tel que la page le décrit (ou recalculé ici quand elle dort).
struct Trace {
    struct Manoeuvre { let at: Double, s: Double, texte: String, voix: String, alerte: String }
    var id = 0
    var co: [(lon: Double, lat: Double)] = []
    var man: [Manoeuvre] = []
    var mode = "car", nom = ""
    var but = (lon: 0.0, lat: 0.0)
    var via: [(lon: Double, lat: Double)] = []
    var options: Any?

    init?(json t: String) {
        guard let d = t.data(using: .utf8), let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
              let c = o["co"] as? [[Double]], c.count > 1, let m = o["M"] as? [[String: Any]], !m.isEmpty, let b = o["but"] as? [Double], b.count > 1 else { return nil }
        id = o["id"] as? Int ?? 0; co = c.compactMap { $0.count > 1 ? ($0[0], $0[1]) : nil }
        man = m.map { Manoeuvre(at: $0["at"] as? Double ?? 0, s: $0["s"] as? Double ?? 0, texte: $0["t"] as? String ?? "", voix: $0["v"] as? String ?? "", alerte: $0["al"] as? String ?? "") }
        mode = o["mode"] as? String ?? "car"; nom = o["n"] as? String ?? ""; but = (b[0], b[1])
        via = (o["via"] as? [[Double]] ?? []).compactMap { $0.count > 1 ? ($0[0], $0[1]) : nil }; options = o["opt"]
    }

    /// Même demande que la page, depuis la position actuelle.
    func demande(lat: Double, lon: Double) -> URL? {
        let pts = [(lon: lon, lat: lat)] + via + [but]
        var q: [String: Any] = ["costing": ["foot": "pedestrian", "bike": "bicycle"][mode] ?? "auto", "language": mot("fr-FR", "en-GB"), "units": "kilometers",
                                "locations": pts.enumerated().map { i, p in ["lon": p.lon, "lat": p.lat, "type": i > 0 && i < pts.count - 1 ? "break_through" : "break"] as [String: Any] }]
        if let o = options as? [String: Any] { q["costing_options"] = o }
        guard let d = try? JSONSerialization.data(withJSONObject: q), let t = String(data: d, encoding: .utf8) else { return nil }
        var c = URLComponents(string: "https://valhalla1.openstreetmap.de/route")!
        c.queryItems = [URLQueryItem(name: "json", value: t)]
        return c.url
    }

    /// La réponse de Valhalla remplace le tracé ; destination et étapes restantes ne changent pas.
    mutating func remplace(valhalla d: Data) -> Bool {
        guard let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let t = o["trip"] as? [String: Any], let legs = t["legs"] as? [[String: Any]] else { return false }
        var c: [(lon: Double, lat: Double)] = [], brut: [(Int, [String: Any])] = []
        for l in legs {
            let base = max(0, c.count - 1), p = Trace.decode(l["shape"] as? String ?? "")
            c += c.isEmpty ? p : Array(p.dropFirst())
            for m in l["maneuvers"] as? [[String: Any]] ?? [] { brut.append((base + (m["begin_shape_index"] as? Int ?? 0), m)) }
        }
        guard c.count > 1, !brut.isEmpty else { return false }
        let D = Trace.cumul(c)
        co = c; id = -1
        man = brut.map { i, m in
            let t = m["instruction"] as? String ?? "", v = m["verbal_pre_transition_instruction"] as? String ?? t
            return Manoeuvre(at: D[min(i, D.count - 1)], s: m["time"] as? Double ?? 0, texte: t, voix: v, alerte: m["verbal_transition_alert_instruction"] as? String ?? v)
        }
        return true
    }

    static func cumul(_ c: [(lon: Double, lat: Double)]) -> [Double] {
        var D = [0.0]
        for i in 1..<c.count { D.append(D[i - 1] + Prix.metres(c[i - 1].lat, c[i - 1].lon, c[i].lat, c[i].lon)) }
        return D
    }

    static func decode(_ s: String) -> [(lon: Double, lat: Double)] {
        var R: [(lon: Double, lat: Double)] = [], la = 0, lo = 0, i = 0; let o = Array(s.utf8)
        func n() -> Int { var r = 0, d = 0; while i < o.count { let b = Int(o[i]) - 63; i += 1; r |= (b & 31) << d; d += 5; if b < 32 { break } }; return r & 1 == 1 ? ~(r >> 1) : r >> 1 }
        while i < o.count { la += n(); lo += n(); R.append((Double(lo) / 1e6, Double(la) / 1e6)) }
        return R
    }
}

/// Guidage de secours, sans la page : mêmes règles qu'elle pour se recaler sur le tracé et parler au bon moment.
final class Secours {
    struct Sortie { var voix: [String] = []; var etape: GuidageAttributes.ContentState?; var recalcule = false; var arrive = false }

    private(set) var trace: Trace
    private var D: [Double]
    private var k = 0, hors = 0, at: Double?, vit = 0.0
    private var dit: [Int: Int] = [:]
    private(set) var fini = false
    /// Dernière consigne dite, pour que la page ne la répète pas à son réveil.
    var memoire: (i: Int, k: Int)? { dit.max { $0.key < $1.key }.map { ($0.key, $0.value) } }

    init(_ t: Trace) { trace = t; D = Trace.cumul(t.co) }

    func note(_ i: Int, _ e: Int) { dit[i] = max(dit[i] ?? 0, e) }
    func change(_ t: Trace) { trace = t; D = Trace.cumul(t.co); k = 0; hors = 0; at = nil; dit = [:] }

    func avance(lat: Double, lon: Double, precision: Double, vitesse: Double?, maintenant: Date = Date()) -> Sortie {
        var r = Sortie()
        guard !fini, precision <= 120 else { return r }
        if let v = vitesse, v >= 0 { vit = v }
        let C = trace.co, voiture = trace.mode == "car", kx = cos(lat * .pi / 180) * 111320, ky = 111320.0
        func cherche(_ a: Int, _ b: Int) -> (d: Double, i: Int, t: Double) {
            var o = (d: 1e9, i: 0, t: 0.0)
            for i in max(1, a)..<max(max(1, a), min(C.count, b)) {
                let ax = (C[i - 1].lon - lon) * kx, ay = (C[i - 1].lat - lat) * ky, dx = (C[i].lon - C[i - 1].lon) * kx, dy = (C[i].lat - C[i - 1].lat) * ky
                let l = dx * dx + dy * dy, t = l > 0 ? max(0, min(1, -(ax * dx + ay * dy) / l)) : 0, d = hypot(ax + dx * t, ay + dy * t)
                if d < o.d - 0.01 { o = (d, i, t) }
            }
            return o
        }
        var av = k; while av < C.count, D[av] < D[k] + 800 { av += 1 }
        var s = cherche(k - 4, av + 2)
        let lim = max(voiture ? 40 : 28, precision * 1.4)
        if s.d > lim, at == nil { let e = cherche(1, C.count); if e.d < s.d { s = e } }
        let sur = s.d <= lim
        if sur { k = s.i; hors = 0; at = D[s.i - 1] + (D[s.i] - D[s.i - 1]) * s.t } else { hors += 1 }
        let ici = at ?? 0, M = trace.man
        trace.via.removeAll { Prix.metres(lat, lon, $0.lat, $0.lon) < 120 }
        if sur && D.last! - ici < (voiture ? 30 : 15) || Prix.metres(lat, lon, trace.but.lat, trace.but.lon) < 20 {
            fini = true; r.arrive = true; r.voix = [mot("Vous êtes arrivé.", "You have arrived.")]
            r.etape = .init(distance: "", consigne: mot("Vous êtes arrivé : ", "You have arrived: ") + trace.nom, arrivee: "")
            return r
        }
        let ni = M.firstIndex { $0.at > ici + (voiture ? 8 : 4) }, m = M[ni ?? M.count - 1], d = max(0, m.at - ici)
        let pi = max(0, (ni ?? M.count) - 1), pr = M[pi]
        var reste = pr.s * min(1, d / max(1, m.at - pr.at))
        if let n = ni { for i in n..<M.count { reste += M[i].s } }
        let h = DateFormatter(); h.locale = Locale(identifier: "fr_FR"); h.dateFormat = "HH:mm"
        r.etape = .init(distance: Self.court(d), consigne: m.texte, arrivee: mot("Arrivée", "Arrival") + " \(h.string(from: maintenant.addingTimeInterval(reste))), \(Self.duree(reste)), \(Self.km(D.last! - ici))")
        if hors >= 3 { r.recalcule = true; return r }
        if sur, let n = ni, n > 0 {
            let v = max(vit, voiture ? 6 : 1.2), loin = voiture ? max(250, min(2000, v * 28)) : trace.mode == "bike" ? 150 : 0
            let pres = voiture ? max(45, v * 7) : trace.mode == "bike" ? 40.0 : 22.0, e = dit[n] ?? 0
            if d <= pres, e < 2 { dit[n] = 2; r.voix.append(m.voix) }
            else if loin > 0, d <= loin, d > pres * 1.8, e < 1 { dit[n] = 1; r.voix.append(Self.dans(d) + m.alerte.prefix(1).lowercased() + m.alerte.dropFirst()) }
        }
        return r
    }

    static func court(_ d: Double) -> String { if d < 30 { return mot("maintenant", "now") }; if d < 975 { let p = d < 200 ? 10.0 : 50.0; return "\(Int((d / p).rounded() * p)) m" }; return nombre(d / 1000, d < 10000 ? 1 : 0) + " km" }
    static func km(_ d: Double) -> String { d < 1000 ? "\(Int((d / 10).rounded() * 10)) m" : nombre(d / 1000, d < 1e5 ? 1 : 0) + " km" }
    static func duree(_ s: Double) -> String { let m = max(1, Int((s / 60).rounded())); return m < 60 ? "\(m) min" : String(format: "%d h %02d", m / 60, m % 60) }
    static func dans(_ d: Double) -> String {
        if d < 950 { let m = Int((d / 50).rounded() * 50); return mot("Dans \(m) mètres, ", "In \(m) metres, ") }
        let k = (d / 500).rounded() / 2
        let n = k == k.rounded() ? "\(Int(k))" : nombre(k, 1)
        return mot("Dans \(n) kilomètre\(d >= 1750 ? "s" : ""), ", "In \(n) kilometre\(k == 1 ? "" : "s"), ")
    }
}
