import CoreLocation
import SwiftUI
import WebKit
import XCTest
@testable import LaCarte

/// La vraie page, dans la vraie application, sur un iPhone simulé.
@MainActor final class EssaisPage: XCTestCase {
    private var vc: PageVC { (UIApplication.shared.connectedScenes.first as! UIWindowScene).windows.first!.rootViewController as! PageVC }

    private func js(_ s: String) async -> Any? { await withCheckedContinuation { c in vc.web.evaluateJavaScript(s) { r, _ in c.resume(returning: r) } } }
    private func attend(_ s: String, _ t: Double = 60) async -> Bool {
        let f = Date().addingTimeInterval(t)
        while Date() < f { if await js("!!(\(s))") as? Bool == true { return true }; try? await Task.sleep(nanoseconds: 500_000_000) }
        return false
    }
    private func photo(_ n: String) async {
        let c = WKSnapshotConfiguration()
        if let i = try? await vc.web.takeSnapshot(configuration: c) { let a = XCTAttachment(image: i); a.name = n; a.lifetime = .keepAlways; add(a) }
    }
    private func clique(_ t: String) async -> Bool { await js("(()=>{const b=[...document.querySelectorAll('button,a.btn')].find(b=>b.offsetParent&&b.textContent.trim().startsWith('\(t)'));b?.click();return!!b})()") as? Bool ?? false }
    private func va(_ lat: Double, _ lon: Double, _ v: Double) {
        vc.guidage.recoit(CLLocation(coordinate: .init(latitude: lat, longitude: lon), altitude: 90, horizontalAccuracy: 5, verticalAccuracy: 5, course: -1, speed: v, timestamp: Date()))
    }

    func test1Carte() async {
        let ouverte = await attend("window.__carte", 90); XCTAssertTrue(ouverte)
        let pont = await js("[!!window.CarteAppli,/LaCarte\\/\\d+ iOS/.test(navigator.userAgent),'caches' in window&&'serviceWorker' in navigator]") as? [Bool]
        XCTAssertEqual(pont, [true, true, true], "pont, version, hors réseau possible")
        let sw = await attend("navigator.serviceWorker.controller", 40); XCTAssertTrue(sw, "service worker actif")
        try? await Task.sleep(nanoseconds: 9_000_000_000)
        await photo("carte")
        print("BANC lieux", await js("document.body.innerText.slice(0,200)") ?? "")
    }

    func test2Position() async {
        _ = await attend("window.__carte", 90)
        vc.guidage.ecoute(true)
        va(47.9977, 2.7327, 0)
        _ = await js("window.__p=0;navigator.geolocation.getCurrentPosition(p=>{window.__p=p.coords.latitude},()=>{window.__p=-1},{timeout:15000});1")
        try? await Task.sleep(nanoseconds: 500_000_000); va(47.9977, 2.7327, 0)
        let recu = await attend("window.__p", 20); XCTAssertTrue(recu)
        print("BANC position", await js("window.__p") ?? "")
    }

    func test3GuidageEtRelais() async throws {
        _ = await attend("window.__carte", 90)
        vc.guidage.ecoute(true); va(47.9977, 2.7327, 0)
        vc.ouvre(Lien.vers([("aller", "48.0063,2.7430"), ("nom", "Gare")]))
        for _ in 0..<8 { va(47.9977, 2.7327, 0); try await Task.sleep(nanoseconds: 700_000_000) }
        let pret = await attend("[...document.querySelectorAll('button')].some(b=>b.textContent.includes('Démarrer le guidage'))", 40)
        try await Task.sleep(nanoseconds: 4_000_000_000); await photo("trajet"); XCTAssertTrue(pret)
        let parti = await clique("Démarrer le guidage"); XCTAssertTrue(parti)
        try await Task.sleep(nanoseconds: 3_000_000_000)
        XCTAssertTrue(vc.guidage.actif, "guidage lancé côté téléphone")
        let tr = try XCTUnwrap(vc.guidage.secours?.trace, "trajet gardé"); XCTAssertEqual(tr.nom, "Gare"); XCTAssertGreaterThan(tr.man.count, 2)
        // la page guide
        let pts = points(tr, 12), moitie = pts.count * 7 / 10
        for p in pts[..<moitie] { va(p.0, p.1, 12); try await Task.sleep(nanoseconds: 220_000_000) }
        await photo("guidage")
        let parPage = vc.guidage.voix.dites; print("BANC page", parPage); XCTAssertGreaterThan(parPage.count, 1); XCTAssertFalse(vc.guidage.relais)
        // la page dort : elle ne répond plus et l'application n'est plus devant
        let vraie = vc.guidage.page
        vc.guidage.page = { _, _, _ in }; vc.guidage.forceArrierePlan = true; vc.guidage.patience = 0.5
        for p in pts[moitie...] { va(p.0, p.1, 12); try await Task.sleep(nanoseconds: 120_000_000) }
        XCTAssertTrue(vc.guidage.relais, "le téléphone a pris le relais")
        let seul = Array(vc.guidage.voix.dites.dropFirst(parPage.count)); print("BANC téléphone", seul)
        XCTAssertEqual(seul.last, "Vous êtes arrivé."); XCTAssertEqual(Set(seul).count, seul.count, "aucune consigne répétée")
        vc.guidage.page = vraie; vc.guidage.forceArrierePlan = false; vc.guidage.patience = 3
        vc.guidage.termine(); _ = await clique("Quitter")
    }

    func test4HorsReseau() async throws {
        _ = await attend("window.__carte", 90)
        let r = await js("(async()=>{const c=await caches.open('essai-ios');await c.put('/essai',new Response('ok'));const t=await(await c.match('/essai')).text();await caches.delete('essai-ios');return t})().then(t=>window.__c=t);1"); _ = r
        let garde = await attend("window.__c==='ok'", 10); XCTAssertTrue(garde)
        print("BANC gardé", await js("performance.getEntriesByType('resource').length") ?? 0)
    }

    func test5Widgets() async throws {
        let exemple = [Station(id: "1", prix: 1.612, nom: "Super U", ville: "Amilly", lat: 48, lon: 2.7, metres: 1270), Station(id: "2", prix: 1.629, nom: "Carrefour", ville: "Montargis", lat: 48, lon: 2.7, metres: 850), Station(id: "3", prix: 1.699, nom: "TotalEnergies", ville: "Villemandeur", lat: 48, lon: 2.7, metres: 3400)]
        // de vrais prix du jour pour l'image de la fiche ; l'exemple sert si le service ne répond pas
        let vrais = (try? await Prix.lit(Reglages(#"{"maison":{"lat":47.9977,"lon":2.7327},"fuel":"gazole","noms":[[47.978,2.76,"Total"],[47.918,2.739,"Total Access"],[47.978,2.733,"E.Leclerc"]]}"#))) ?? []
        let s = vrais.count > 2 ? vrais : exemple; print("BANC widgets", vrais.count > 2 ? "vrais prix" : "exemple")
        func pose(_ n: String, _ w: Double, _ h: Double, _ v: some View) { let r = ImageRenderer(content: v.padding(16).frame(width: w, height: h).background(Color.fondWidget)); r.scale = 3; if let i = r.uiImage { let a = XCTAttachment(image: i); a.name = n; a.lifetime = .keepAlways; add(a) } else { XCTFail(n) } }
        pose("widget-recherche", 338, 158, VueRecherche()); pose("widget-petit", 158, 158, VueRecherche(petit: true))
        pose("widget-carburant", 338, 158, VueCarburant(e: .init(date: Date(), stations: s), lignes: 2))
        pose("widget-vide", 338, 158, VueCarburant(e: .init(date: Date(), maison: false)))
        let r = ImageRenderer(content: VueGuidage(destination: "Gare de Montargis", s: .init(distance: "350 m", consigne: "Tournez à droite dans Rue Dorée.", arrivee: "Arrivée 16:53, 12 min, 7,4 km")).frame(width: 360).background(Color.marque)); r.scale = 3
        if let i = r.uiImage { let a = XCTAttachment(image: i); a.name = "ecran-verrouille"; a.lifetime = .keepAlways; add(a) }
    }

    /// Réglée en anglais, La Carte parle anglais : page, voix, relais du téléphone et widgets.
    func test6Anglais() async throws {
        _ = await attend("window.__carte", 90)
        _ = await js("localStorage.setItem('carte.opt',JSON.stringify({langue:'en'}));location.reload();1"); try await Task.sleep(nanoseconds: 4_000_000_000)
        let anglais = await attend("window.__carte&&document.documentElement.lang==='en'", 90); XCTAssertTrue(anglais); try await Task.sleep(nanoseconds: 3_000_000_000)
        XCTAssertTrue(Langue.anglais, "langue reçue de la page")
        vc.guidage.ecoute(true); va(47.9977, 2.7327, 0)
        vc.ouvre(Lien.vers([("aller", "48.0063,2.7430"), ("nom", "Gare")]))
        for _ in 0..<8 { va(47.9977, 2.7327, 0); try await Task.sleep(nanoseconds: 700_000_000) }
        let pret = await attend("[...document.querySelectorAll('button')].some(b=>b.textContent.trim()==='Start')", 40); try await Task.sleep(nanoseconds: 3_000_000_000); await photo("en-trajet"); XCTAssertTrue(pret)
        let avant = vc.guidage.voix.dites.count, parti = await clique("Start"); XCTAssertTrue(parti); try await Task.sleep(nanoseconds: 3_000_000_000)
        let tr = try XCTUnwrap(vc.guidage.secours?.trace, "trajet gardé"), pts = points(tr, 12), moitie = pts.count / 2
        for p in pts[..<moitie] { va(p.0, p.1, 12); try await Task.sleep(nanoseconds: 220_000_000) }
        await photo("en-guidage"); let vraie = vc.guidage.page
        vc.guidage.page = { _, _, _ in }; vc.guidage.forceArrierePlan = true; vc.guidage.patience = 0.5
        for p in pts[moitie...] { va(p.0, p.1, 12); try await Task.sleep(nanoseconds: 120_000_000) }
        let dites = Array(vc.guidage.voix.dites.dropFirst(avant)); print("BANC anglais", dites)
        XCTAssertEqual(dites.last, "You have arrived."); XCTAssertGreaterThan(dites.count, 2); XCTAssertFalse(dites.contains { $0.contains("ournez") || $0.contains("arrivé") || $0.contains("parti") })
        func pose(_ n: String, _ w: Double, _ h: Double, _ v: some View) { let r = ImageRenderer(content: v.padding(16).frame(width: w, height: h).background(Color.fondWidget)); r.scale = 3; if let i = r.uiImage { let a = XCTAttachment(image: i); a.name = n; a.lifetime = .keepAlways; add(a) } }
        pose("en-widget-recherche", 338, 158, VueRecherche()); pose("en-widget-petit", 158, 158, VueRecherche(petit: true)); pose("en-widget-vide", 338, 158, VueCarburant(e: .init(date: Date(), maison: false)))
        let vrais = (try? await Prix.lit(Reglages(#"{"maison":{"lat":47.9977,"lon":2.7327},"fuel":"gazole","fuelN":"Diesel","noms":[[47.978,2.76,"Total"],[47.918,2.739,"Total Access"],[47.978,2.733,"E.Leclerc"]]}"#))) ?? []; print("BANC prix anglais", vrais.prefix(2).map { "\($0.prixTexte) \($0.nom) \($0.distance)" })
        pose("en-widget-carburant", 338, 158, VueCarburant(e: .init(date: Date(), stations: vrais.count > 1 ? vrais : [Station(id: "1", prix: 1.612, nom: "Super U", ville: "Amilly", lat: 48, lon: 2.7, metres: 1270), Station(id: "2", prix: 1.629, nom: "Carrefour", ville: "Montargis", lat: 48, lon: 2.7, metres: 850)]), lignes: 2))
        let r = ImageRenderer(content: VueGuidage(destination: "Montargis station", s: .init(distance: "350 m", consigne: "Turn right onto Rue Dorée.", arrivee: "Arrival 16:53, 12 min, 7.4 km")).frame(width: 360).background(Color.marque)); r.scale = 3
        if let i = r.uiImage { let a = XCTAttachment(image: i); a.name = "en-ecran-verrouille"; a.lifetime = .keepAlways; add(a) }
        vc.guidage.page = vraie; vc.guidage.forceArrierePlan = false; vc.guidage.patience = 3; vc.guidage.termine()
        _ = await js("localStorage.setItem('carte.opt',JSON.stringify({langue:'fr'}));location.reload();1"); try await Task.sleep(nanoseconds: 4_000_000_000); _ = await attend("window.__carte", 60); try await Task.sleep(nanoseconds: 2_000_000_000); XCTAssertFalse(Langue.anglais, "retour au français")
    }

    /// Un point tous les tant de mètres le long du tracé.
    private func points(_ t: Trace, _ pas: Double) -> [(Double, Double)] {
        let D = Trace.cumul(t.co); var R: [(Double, Double)] = [], i = 1
        for m in stride(from: 0.0, through: D.last!, by: pas) { while i < D.count - 1, D[i] < m { i += 1 }; let k = (m - D[i - 1]) / max(0.01, D[i] - D[i - 1]); R.append((t.co[i - 1].lat + (t.co[i].lat - t.co[i - 1].lat) * k, t.co[i - 1].lon + (t.co[i].lon - t.co[i - 1].lon) * k)) }
        R.append((t.co.last!.lat, t.co.last!.lon)); return R
    }
}
