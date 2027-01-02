import XCTest
@testable import LaCarte

/// Le guidage de secours, sans page ni réseau (sauf le dernier essai).
final class EssaisSecours: XCTestCase {
    // 1 km vers le nord, puis 600 m vers l'est
    private let dLat = 1000 / 111320.0, dLon = 600 / (111320.0 * cos(48.01 * Double.pi / 180))
    private func trajet() -> Trace {
        let o: [String: Any] = ["id": 3, "n": "Gare", "mode": "car", "but": [2.73 + dLon, 48 + dLat], "via": [], "co": [[2.73, 48.0], [2.73, 48 + dLat], [2.73 + dLon, 48 + dLat]],
            "M": [["at": 0, "s": 70, "t": "Partez.", "v": "Partez.", "al": "Partez."], ["at": 1000, "s": 45, "t": "Tournez à droite dans D 94.", "v": "Tournez à droite dans D 94.", "al": "Tournez à droite dans D 94."], ["at": 1600, "s": 0, "t": "Arrivée.", "v": "Arrivée.", "al": "Arrivée."]]]
        return Trace(json: String(data: try! JSONSerialization.data(withJSONObject: o), encoding: .utf8)!)!
    }

    func testConsignesDansLOrdre() {
        let s = Secours(trajet()); var dit: [String] = [], etapes: [String] = [], arrive = false
        for m in stride(from: 0.0, through: 1600, by: 14) {
            let p = m < 1000 ? (48 + m / 111320, 2.73) : (48 + dLat, 2.73 + (m - 1000) / 600 * dLon)
            let r = s.avance(lat: p.0 + 0.00003, lon: p.1, precision: 6, vitesse: 14)
            dit += r.voix; if let e = r.etape { etapes.append(e.distance) }; arrive = arrive || r.arrive
        }
        print("BANC", dit, etapes.prefix(4))
        XCTAssertEqual(dit.count, 5)
        XCTAssertEqual(dit.first, "Dans 400 mètres, tournez à droite dans D 94.")
        XCTAssertEqual(dit[1], "Tournez à droite dans D 94.")
        XCTAssertEqual(dit.last, "Vous êtes arrivé.")
        XCTAssertTrue(arrive); XCTAssertEqual(etapes.first, "1,0 km")
    }

    func testNeRepetePasLaPage() {
        let s = Secours(trajet()); s.note(1, 1)
        XCTAssertEqual(s.avance(lat: 48 + 700 / 111320, lon: 2.73, precision: 6, vitesse: 14).voix, [])
    }

    func testHorsTrajet() {
        let s = Secours(trajet()); _ = s.avance(lat: 48.001, lon: 2.73, precision: 6, vitesse: 14)
        var n = 0
        for i in 1...4 { if s.avance(lat: 48.001, lon: 2.73 + Double(i) * 0.002, precision: 6, vitesse: 14).recalcule { n += 1 } }
        XCTAssertEqual(n, 2)
    }

    override func setUp() { _ = Langue.note("fr") }
    override func tearDown() { _ = Langue.note("fr") }

    /// La Carte réglée en anglais : consignes de secours, voix et widgets suivent.
    func testAnglais() {
        XCTAssertTrue(Langue.note("en")); XCTAssertFalse(Langue.note("de"))
        XCTAssertEqual(Secours.dans(300), "In 300 metres, "); XCTAssertEqual(Secours.dans(1000), "In 1 kilometre, "); XCTAssertEqual(Secours.dans(1500), "In 1.5 kilometres, "); XCTAssertEqual(Secours.court(1240), "1.2 km"); XCTAssertEqual(Secours.court(10), "now")
        let s = Secours(trajet()), r = s.avance(lat: 48.001, lon: 2.73, precision: 6, vitesse: 14); XCTAssertTrue(r.etape?.arrivee.hasPrefix("Arrival ") == true, r.etape?.arrivee ?? "")
        XCTAssertTrue(s.trace.demande(lat: 48, lon: 2.73)!.absoluteString.contains("en-GB"))
        let v = Station(id: "1", prix: 1.659, nom: "Super U", ville: "Amilly", lat: 48, lon: 2.7, metres: 1270); XCTAssertEqual(v.prixTexte, "€1.659"); XCTAssertEqual(v.distance, "1.3 km")
        XCTAssertEqual(Voix.voix("en")?.language.prefix(2), "en"); XCTAssertEqual(Voix.voix("fr")?.language.prefix(2), "fr"); print("BANC voix", Voix.voix("en")?.name ?? "aucune", Voix.voix("fr")?.name ?? "aucune")
        XCTAssertEqual(Set(Bundle.main.localizations), ["en", "fr"])
        let t = { (l: String) in Bundle(path: Bundle.main.path(forResource: l, ofType: "lproj")!)!.localizedString(forKey: "NSLocationWhenInUseUsageDescription", value: nil, table: "InfoPlist") }
        XCTAssertTrue(t("en").hasPrefix("To show")); XCTAssertTrue(t("fr").hasPrefix("Pour vous situer"))
    }

    func testTextes() {
        XCTAssertEqual(Voix.lisible("Prenez D 94 puis N7"), "Prenez départementale 94 puis nationale 7")
        XCTAssertEqual(Secours.dans(2000), "Dans 2 kilomètres, "); XCTAssertEqual(Secours.dans(1500), "Dans 1,5 kilomètre, ")
        XCTAssertEqual(Secours.duree(3900), "1 h 05"); XCTAssertEqual(Prix.commune("SAINT-MAURICE-SUR-FESSARD"), "Saint-Maurice-sur-Fessard")
        XCTAssertEqual(PageVC.adresse(Lien.vers([("aller", "48.0,2.7"), ("nom", "Super U & Cie")]))?.absoluteString, "https://carte.tousco.org/?aller=48.0,2.7&nom=Super%20U%20%26%20Cie")
        XCTAssertNil(PageVC.adresse(URL(string: "https://exemple.fr/?aller=maison")!))
    }

    func testPrixCarburant() {
        let iso = ISO8601DateFormatter(), j = iso.string(from: Date()), vieux = iso.string(from: Date().addingTimeInterval(-20 * 86400))
        let r = Reglages(#"{"maison":{"lat":48.0,"lon":2.73},"fuel":"e10","fuelN":"SP95-E10","noms":[[48.01,2.73,"Super U","45200001"]]}"#)
        let d = #"{"results":[{"id":45200001,"ville":"AMILLY","adresse":"RUE X","geom":{"lat":48.01,"lon":2.73},"e10_prix":1.659,"e10_maj":"\#(j)"},{"id":2,"ville":"MONTARGIS","adresse":"12 RUE DU PORT","geom":{"lat":48.0,"lon":2.74},"e10_prix":1.6,"e10_maj":"\#(j)"},{"id":3,"ville":"GIEN","adresse":"Z","geom":{"lat":48.0,"lon":2.74},"e10_prix":1.2,"e10_maj":"\#(vieux)"}]}"#.data(using: .utf8)!
        let s = Prix.stations(d, r)
        XCTAssertEqual(s.map(\.nom), ["12 rue du port", "Super U"]); XCTAssertEqual(s[1].prixTexte, "1,659 €"); XCTAssertEqual(s[1].distance, "1,1 km")
    }

    func testRecalculEnLigne() async throws {
        var t = trajet(); t.but = (2.7430, 48.0063)
        let (d, _) = try await URLSession.shared.data(from: try XCTUnwrap(t.demande(lat: 47.9977, lon: 2.7327)))
        XCTAssertTrue(t.remplace(valhalla: d)); print("BANC recalcul", t.co.count, t.man.map(\.voix).prefix(2))
        XCTAssertEqual(t.co[0].lat, 47.9977, accuracy: 0.002); XCTAssertGreaterThan(t.man.count, 1)
    }

    func testPrixEnLigne() async throws {
        let s = try await Prix.lit(Reglages(#"{"maison":{"lat":47.9977,"lon":2.7327},"fuel":"gazole"}"#))
        print("BANC prix", s.prefix(3).map { "\($0.prixTexte) \($0.nom) \($0.ville) \($0.distance)" }); XCTAssertGreaterThan(s.count, 2)
    }
}
