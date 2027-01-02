import ActivityKit
import CoreLocation
import os
import UIKit

private let carnet = Logger(subsystem: "org.tousco.lacarte", category: "carte")
/// Rien n'est noté dans la version publiée : les annonces disent où l'on passe.
func journal(_ t: String) {
    #if DEBUG
    carnet.notice("\(t, privacy: .public)")
    #endif
}

/// Position du téléphone et guidage, écran éteint compris.
///
/// Chaque position part vers la page, qui guide. iOS peut endormir la page quand l'application n'est plus à l'écran :
/// si elle ne répond plus, `Secours` prend le relais avec le même trajet, jusqu'à ce qu'elle revienne.
final class Guidage: NSObject, CLLocationManagerDelegate {
    /// Envoie un message à la page et rend ce qu'elle répond.
    var page: ((_ fonction: String, _ json: String, _ reponse: @escaping (Any?) -> Void) -> Void)?
    var evalue: ((_ js: String, _ reponse: @escaping (Any?) -> Void) -> Void)?
    let voix = Voix()
    private let gps = CLLocationManager()
    private(set) var actif = false
    private(set) var secours: Secours?
    private(set) var relais = false
    private var pageEcoute = false
    private var enVol: Date?
    private var calcul = Date.distantPast
    private var activite: Any?
    private var derniereEtape: GuidageAttributes.ContentState?
    private var enAttente: String?
    /// Délai sans réponse de la page avant de prendre le relais.
    var patience = 3.0
    /// Pour les essais : fait comme si l'application n'était plus à l'écran.
    var forceArrierePlan = false
    private var devant: Bool { !forceArrierePlan && UIApplication.shared.applicationState != .background }

    override init() {
        super.init()
        gps.delegate = self
        gps.desiredAccuracy = kCLLocationAccuracyBest
        // une activité restée affichée après un arrêt brutal
        if #available(iOS 16.2, *) { for a in Activity<GuidageAttributes>.activities { Task { await a.end(nil, dismissalPolicy: .immediate) } } }
        let c = NotificationCenter.default
        c.addObserver(self, selector: #selector(sort), name: UIApplication.didEnterBackgroundNotification, object: nil)
        c.addObserver(self, selector: #selector(revient), name: UIApplication.willEnterForegroundNotification, object: nil)
    }

    // MARK: position demandée par la page

    func ecoute(_ oui: Bool) {
        pageEcoute = oui
        if oui {
            switch gps.authorizationStatus {
            case .notDetermined: gps.requestWhenInUseAuthorization()
            case .denied, .restricted: page?("__geo", #"{"e":1}"#) { _ in }
            default: demarreGps()
            }
        } else if !actif { arreteGps() }
    }

    private func demarreGps() {
        gps.startUpdatingLocation()
        if CLLocationManager.headingAvailable() { gps.headingFilter = 3; gps.startUpdatingHeading() }
    }
    private func arreteGps() { gps.stopUpdatingLocation(); gps.stopUpdatingHeading() }

    @objc private func sort() { gps.stopUpdatingHeading(); if !actif { gps.stopUpdatingLocation() } }
    @objc private func revient() {
        if pageEcoute || actif { if autorise { demarreGps() } }
        if relais { rend() }
    }
    private var autorise: Bool { [.authorizedWhenInUse, .authorizedAlways].contains(gps.authorizationStatus) }

    // MARK: guidage

    func commence(_ nom: String) {
        switch gps.authorizationStatus {
        case .notDetermined: enAttente = nom; gps.requestWhenInUseAuthorization(); return
        case .denied, .restricted: gpsDit(mot("Le guidage a besoin de la position : autorisez-la dans Réglages > La Carte.", "Navigation needs your location: allow it in Settings > La Carte.")); return
        default: break
        }
        if gps.accuracyAuthorization == .reducedAccuracy { gps.requestTemporaryFullAccuracyAuthorization(withPurposeKey: "guidage") { _ in } }
        actif = true; enVol = nil; relais = false; secours = nil
        gps.activityType = .automotiveNavigation
        gps.pausesLocationUpdatesAutomatically = false
        gps.allowsBackgroundLocationUpdates = Bundle.main.object(forInfoDictionaryKey: "UIBackgroundModes") != nil
        gps.showsBackgroundLocationIndicator = true
        demarreGps()
        UIApplication.shared.isIdleTimerDisabled = true
        litTrace()
        affiche(nom)
        journal("guidage vers \(nom)")
    }

    func arrive() { UIApplication.shared.isIdleTimerDisabled = false; voix.ensuite { [weak self] in if self?.actif == true { self?.finit() } } }

    func termine() { guard actif else { return }; voix.tais(); finit() }

    private func finit() {
        actif = false; relais = false; secours = nil; enVol = nil
        UIApplication.shared.isIdleTimerDisabled = false
        gps.allowsBackgroundLocationUpdates = false
        if !pageEcoute || !devant { arreteGps() }
        ferme()
        journal("guidage terminé")
    }

    private func gpsDit(_ t: String) { page?("__natif", texte(["k": "gps", "e": t])) { _ in } }

    /// Le trajet affiché par la page, gardé ici pour le relais.
    private func litTrace() {
        evalue?("window.__trace?window.__trace():null") { [weak self] r in
            guard let self, self.actif, !self.relais, let t = r as? String, let tr = Trace(json: t) else { return }
            if self.secours?.trace.id != tr.id { self.secours = Secours(tr); journal("trajet gardé : \(tr.co.count) points") }
        }
    }

    func recoit(_ l: CLLocation) {
        var o: [String: Any] = ["k": "pos", "lat": l.coordinate.latitude, "lon": l.coordinate.longitude, "t": l.timestamp.timeIntervalSince1970 * 1000, "pr": max(1, l.horizontalAccuracy)]
        if l.speed >= 0 { o["vit"] = l.speed }
        if l.course >= 0, l.speed > 0.5 { o["cap"] = l.course }
        if pageEcoute, devant { page?("__geo", texte(o)) { _ in } }
        guard actif else { return }
        // une seule question à la fois : endormie, la page ne doit pas recevoir d'un coup des centaines de vieilles positions
        if enVol == nil, !relais {
            enVol = Date()
            page?("__natif", texte(o)) { [weak self] r in self?.reponse(r) }
        }
        if !relais, !devant, let d = enVol, Date().timeIntervalSince(d) > patience, secours != nil { relais = true; journal("la page dort, le téléphone guide") }
        if relais { guide(l) }
    }

    /// La page a traité la position : elle guide, on note où elle en est.
    private func reponse(_ r: Any?) {
        enVol = nil
        guard actif else { return }
        if relais { if devant { rend() }; return }
        guard let e = r as? [String: Any], let id = e["id"] as? Int else { return }
        if id != secours?.trace.id { litTrace() } else if let i = e["i"] as? Int, let k = e["k"] as? Int, i > 0, k > 0 { secours?.note(i, k) }
    }

    /// La page est revenue : elle reprend, sans répéter la dernière consigne.
    private func rend() {
        relais = false; enVol = nil
        journal("la page guide de nouveau")
        if secours?.fini == true { page?("__natif", texte(["k": "stop"])) { _ in }; finit(); return }
        if let m = secours?.memoire, let id = secours?.trace.id { page?("__natif", texte(["k": "dit", "id": id, "i": m.i, "e": m.k])) { _ in } }
        if secours?.trace.id == -1 { secours = nil }
    }

    private func guide(_ l: CLLocation) {
        guard let s = secours, !s.fini else { return }
        let r = s.avance(lat: l.coordinate.latitude, lon: l.coordinate.longitude, precision: l.horizontalAccuracy, vitesse: l.speed)
        if let e = r.etape { etape(e) }
        if !r.voix.isEmpty { voix.dit(r.voix.joined(separator: " ")) }
        if r.arrive { voix.ensuite { [weak self] in guard let self, self.actif else { return }; self.gps.allowsBackgroundLocationUpdates = false; self.arreteGps(); self.ferme() } }
        if r.recalcule, Date().timeIntervalSince(calcul) > 9 { recalcule(l) }
    }

    private func recalcule(_ l: CLLocation) {
        calcul = Date()
        guard let t = secours?.trace, let u = t.demande(lat: l.coordinate.latitude, lon: l.coordinate.longitude) else { return }
        var q = URLRequest(url: u); q.timeoutInterval = 15
        URLSession.shared.dataTask(with: q) { [weak self] d, _, _ in
            DispatchQueue.main.async {
                guard let self, self.actif, self.relais, let d else { return }
                var n = t
                guard n.remplace(valhalla: d) else { return }
                self.secours?.change(n)
                self.voix.dit(mot("Nouvel itinéraire. ", "New route. ") + (n.man.first?.voix ?? ""))
            }
        }.resume()
    }

    // MARK: écran verrouillé

    func etape(_ e: GuidageAttributes.ContentState) {
        guard e != derniereEtape else { return }
        derniereEtape = e
        if #available(iOS 16.2, *), let a = activite as? Activity<GuidageAttributes> { Task { await a.update(ActivityContent(state: e, staleDate: Date().addingTimeInterval(300))) } }
    }
    private func affiche(_ nom: String) {
        derniereEtape = nil
        guard #available(iOS 16.2, *), ActivityAuthorizationInfo().areActivitiesEnabled else { return }
        ferme()
        let e = GuidageAttributes.ContentState(distance: "", consigne: mot("Recherche de votre position…", "Finding your location…"), arrivee: "")
        do { activite = try Activity.request(attributes: GuidageAttributes(destination: nom), content: ActivityContent(state: e, staleDate: nil)); journal("écran verrouillé prêt") } catch { journal("écran verrouillé : \(error)") }
    }
    private func ferme() {
        if #available(iOS 16.2, *), let a = activite as? Activity<GuidageAttributes> { Task { await a.end(nil, dismissalPolicy: .immediate) } }
        activite = nil
    }

    // MARK: réponses du GPS

    func locationManager(_ m: CLLocationManager, didUpdateLocations L: [CLLocation]) { if let l = L.last, l.horizontalAccuracy >= 0 { recoit(l) } }
    func locationManager(_ m: CLLocationManager, didUpdateHeading h: CLHeading) {
        guard pageEcoute, devant, h.headingAccuracy >= 0 else { return }
        let c = h.trueHeading >= 0 ? h.trueHeading : h.magneticHeading
        page?("__cap", "\(c)") { _ in }
    }
    func locationManager(_ m: CLLocationManager, didFailWithError e: Error) {
        guard (e as? CLError)?.code == .denied else { return }
        if pageEcoute { page?("__geo", #"{"e":1}"#) { _ in } }
        if actif { gpsDit(mot("Activez la localisation du téléphone.", "Turn on your phone's location.")) }
    }
    func locationManagerDidChangeAuthorization(_ m: CLLocationManager) {
        guard gps.authorizationStatus != .notDetermined else { return }
        if pageEcoute { ecoute(true) }
        if let n = enAttente { enAttente = nil; commence(n) }
    }

    private func texte(_ o: [String: Any]) -> String { (try? JSONSerialization.data(withJSONObject: o)).flatMap { String(data: $0, encoding: .utf8) } ?? "{}" }
}
