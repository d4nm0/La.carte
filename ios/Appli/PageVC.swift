import AuthenticationServices
import UIKit
import WebKit
import WidgetKit

/// Affiche la carte en ligne et lui prête la voix, la position et les fichiers du téléphone.
final class PageVC: UIViewController, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, ASWebAuthenticationPresentationContextProviding, UIAdaptivePresentationControllerDelegate {
    static let hote = "carte.tousco.org"
    static let site = URL(string: "https://\(hote)/")!

    var depart = PageVC.site
    let guidage = Guidage()
    private(set) var web: WKWebView!
    private let panne = UIStackView()
    private var chargee = false
    private var morte = false
    private var connexion: ASWebAuthenticationSession?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(named: "Fond")
        let c = WKWebViewConfiguration(), u = c.userContentController
        // nécessaire au mode hors réseau de la page (service worker)
        c.limitsNavigationsToAppBoundDomains = true
        c.allowsInlineMediaPlayback = true
        c.websiteDataStore = .default()
        let v = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "9"
        c.applicationNameForUserAgent = "Version/16.4 Mobile/15E148 Safari/604.1 LaCarte/\(v) iOS VoixLangue"
        if let f = Bundle.main.url(forResource: "pont", withExtension: "js"), let js = try? String(contentsOf: f, encoding: .utf8) {
            u.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }
        u.add(Relais(self), name: "carte")
        if #available(iOS 17, *) { c.preferences.inactiveSchedulingPolicy = .none }
        web = WKWebView(frame: view.bounds, configuration: c)
        web.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        web.navigationDelegate = self; web.uiDelegate = self
        web.isOpaque = false; web.backgroundColor = view.backgroundColor
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.bounces = false
        web.allowsLinkPreview = false
        #if DEBUG
        web.isInspectable = true
        #endif
        view.addSubview(web)
        ecranPanne()
        guidage.page = { [weak self] f, j, r in self?.web.evaluateJavaScript(f == "__natif" ? "window.__natif&&__natif(\(Self.chaine(j)))" : "window.\(f)&&\(f)(\(j))") { x, _ in r(x) } }
        guidage.evalue = { [weak self] js, r in self?.web.evaluateJavaScript(js) { x, _ in r(x) } }
        NotificationCenter.default.addObserver(self, selector: #selector(revient), name: UIApplication.willEnterForegroundNotification, object: nil)
        #if DEBUG
        if let l = ProcessInfo.processInfo.environment["ESSAI_LIEN"], let u = URL(string: l), let v = Self.adresse(u) { depart = v }
        // essai en vrai : le guidage démarre dès que le trajet est affiché
        if ProcessInfo.processInfo.environment["ESSAI_GUIDE"] != nil {
            Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] m in
                self?.guidage.evalue?("(()=>{const b=[...document.querySelectorAll('button')].find(b=>/Démarrer le guidage|^Start$/.test(b.textContent.trim()));b?.click();return!!b})()") { if $0 as? Bool == true { m.invalidate() } }
            }
        }
        // captures pour l'App Store : met la page dans l'état voulu (Vitrine/scenes.js)
        if let j = ProcessInfo.processInfo.environment["ESSAI_JS"] {
            var lance = false
            Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] m in
                self?.guidage.evalue?(lance ? "window.__pret||null" : "!!window.__carte") { r in
                    if lance, let t = r as? String { journal("scène prête : \(t)"); m.invalidate() } else if !lance, r as? Bool == true { lance = true; self?.guidage.evalue?(j + ";1") { _ in } }
                }
            }
        }
        #endif
        web.load(URLRequest(url: depart))
    }

    static func chaine(_ t: String) -> String { (try? JSONEncoder().encode(t)).flatMap { String(data: $0, encoding: .utf8) } ?? "\"\"" }
    private func versPage(_ o: [String: Any]) {
        guard let d = try? JSONSerialization.data(withJSONObject: o), let t = String(data: d, encoding: .utf8) else { return }
        guidage.page?("__natif", t) { _ in }
    }

    // MARK: messages de la page

    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) {
        guard m.frameInfo.isMainFrame, m.frameInfo.securityOrigin.host == Self.hote, let t = m.body as? String, let d = t.data(using: .utf8),
              let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let a = o["a"] as? String else { return }
        let s = { (k: String) in o[k] as? String ?? "" }
        switch a {
        case "parle": if !guidage.relais { guidage.voix.dit(s("t"), langue: s("l")) }
        case "langue": if Langue.note(s("l")) { WidgetCenter.shared.reloadAllTimelines() }
        case "tais": guidage.voix.tais()
        case "geo": guidage.ecoute(o["on"] as? Bool ?? false)
        case "guide": guidage.commence(s("n"))
        case "etape": if !guidage.relais { guidage.etape(.init(distance: s("d"), consigne: s("t"), arrivee: s("r"))) }
        case "arrive": guidage.arrive()
        case "fin": guidage.termine()
        case "widget":
            UserDefaults(suiteName: GROUPE)?.set(t, forKey: "page")
            WidgetCenter.shared.reloadTimelines(ofKind: "carburant")
        case "poseWidget": dis(mot("Poser un widget", "Add a widget"), mot("Restez appuyé sur l'écran d'accueil, touchez Modifier puis Ajouter un widget, et cherchez La Carte.", "Press and hold your Home Screen, tap Edit then Add Widget, and search for La Carte."))
        case "partage": partage(s("n"), s("u"))
        case "fichier": enregistre(s("n"), s("t"))
        default: break
        }
    }

    private func dis(_ titre: String, _ t: String) {
        let a = UIAlertController(title: titre, message: t, preferredStyle: .alert); a.addAction(UIAlertAction(title: mot("D'accord", "OK"), style: .default)); present(a, animated: true)
    }

    private func partage(_ n: String, _ u: String) {
        let v = UIActivityViewController(activityItems: [URL(string: u) ?? u], applicationActivities: nil)
        v.popoverPresentationController?.sourceView = view
        v.popoverPresentationController?.sourceRect = CGRect(x: view.bounds.midX, y: view.bounds.maxY - 80, width: 1, height: 1)
        present(v, animated: true)
    }

    private func enregistre(_ n: String, _ t: String) {
        let nom = n.isEmpty ? "ma-carte.geojson" : (n as NSString).lastPathComponent, f = FileManager.default.temporaryDirectory.appendingPathComponent(nom)
        do { try t.write(to: f, atomically: true, encoding: .utf8) } catch { return dis(mot("Enregistrement impossible", "Could not save the file"), mot("Vérifiez la place disponible sur le téléphone.", "Check the free space on your phone.")) }
        present(UIDocumentPickerViewController(forExporting: [f], asCopy: true), animated: true)
    }

    // MARK: liens reçus : widgets, autres applications

    static func adresse(_ u: URL) -> URL? {
        if u.scheme == "https", u.host == hote { return u }
        guard u.scheme == "lacarte" else { return nil }
        var c = URLComponents(url: site, resolvingAgainstBaseURL: false)!
        c.percentEncodedQuery = URLComponents(url: u, resolvingAgainstBaseURL: false)?.percentEncodedQuery
        return c.url
    }

    func ouvre(_ u: URL) {
        guard let v = Self.adresse(u) else { return }
        journal("lien \(v.absoluteString)")
        if chargee { versPage(["k": "lien", "u": v.absoluteString]) } else { depart = v; web.load(URLRequest(url: v)) }
    }

    // MARK: page web

    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler f: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url, a.targetFrame?.isMainFrame != false else { return f(.allow) }
        if a.targetFrame != nil, u.host == Self.hote || u.scheme == "about" || u.scheme == "blob" { return f(.allow) }
        f(.cancel)
        if u.host == "www.openstreetmap.org", u.path.hasPrefix("/oauth2/authorize") { return connecte(u) }
        if ["https", "http", "tel", "mailto", "sms", "maps"].contains(u.scheme ?? "") { UIApplication.shared.open(u) }
    }

    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url, ["https", "http", "tel", "mailto"].contains(u.scheme ?? "") { UIApplication.shared.open(u) }
        return nil
    }

    /// Connexion à OpenStreetMap dans la fenêtre sûre du système : l'application ne voit jamais le mot de passe.
    private func connecte(_ u: URL) {
        connexion = ASWebAuthenticationSession(url: u, callbackURLScheme: "lacarte") { [weak self] r, _ in
            if let r { self?.ouvre(r) } else { self?.web.reload() }
            self?.connexion = nil
        }
        connexion?.presentationContextProvider = self
        connexion?.start()
    }
    func presentationAnchor(for s: ASWebAuthenticationSession) -> ASPresentationAnchor { view.window ?? ASPresentationAnchor() }

    func webView(_ w: WKWebView, didStartProvisionalNavigation n: WKNavigation!) { chargee = false }
    func webView(_ w: WKWebView, didFinish n: WKNavigation!) { chargee = true; panne.isHidden = true }
    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) {
        if (e as NSError).code == NSURLErrorCancelled { return }
        journal("page : \(e)"); panne.isHidden = false
    }

    /// iOS a fermé la page pour récupérer de la mémoire. Pendant un guidage, le téléphone continue seul.
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) {
        journal("page arrêtée par le système"); chargee = false; morte = true
        if UIApplication.shared.applicationState != .background { relance() }
    }
    @objc private func revient() { if morte { relance() } }
    private func relance() {
        morte = false
        var u = Self.site
        if guidage.actif, let t = guidage.secours?.trace, guidage.secours?.fini != true {
            var c = URLComponents(url: u, resolvingAgainstBaseURL: false)!
            c.queryItems = [URLQueryItem(name: "aller", value: "\(t.but.lat),\(t.but.lon)"), URLQueryItem(name: "nom", value: t.nom)]
            u = c.url!
        }
        guidage.termine(); web.load(URLRequest(url: u))
    }

    // questions posées par la page
    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame: WKFrameInfo, completionHandler f: @escaping () -> Void) {
        let a = UIAlertController(title: nil, message: m, preferredStyle: .alert); a.addAction(UIAlertAction(title: mot("D'accord", "OK"), style: .default) { _ in f() }); present(a, animated: true)
    }
    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame: WKFrameInfo, completionHandler f: @escaping (Bool) -> Void) {
        let a = UIAlertController(title: nil, message: m, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: mot("Annuler", "Cancel"), style: .cancel) { _ in f(false) }); a.addAction(UIAlertAction(title: mot("Continuer", "Continue"), style: .default) { _ in f(true) }); present(a, animated: true)
    }

    private func ecranPanne() {
        let t = UILabel(); t.text = mot("La carte ne se charge pas. Vérifiez la connexion.", "The map isn't loading. Check your connection."); t.numberOfLines = 0; t.textAlignment = .center; t.font = .preferredFont(forTextStyle: .title3)
        var c = UIButton.Configuration.filled(); c.title = mot("Réessayer", "Try again"); c.cornerStyle = .capsule; c.baseBackgroundColor = UIColor(red: 0.110, green: 0.408, blue: 0.306, alpha: 1)
        let b = UIButton(configuration: c, primaryAction: UIAction { [weak self] _ in guard let self else { return }; self.panne.isHidden = true; self.web.load(URLRequest(url: self.depart)) })
        panne.axis = .vertical; panne.alignment = .center; panne.spacing = 20; panne.isHidden = true
        panne.addArrangedSubview(t); panne.addArrangedSubview(b); panne.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(panne)
        NSLayoutConstraint.activate([panne.centerYAnchor.constraint(equalTo: view.centerYAnchor), panne.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 32), panne.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -32)])
    }
}

/// Évite que la page et son contrôleur se retiennent l'un l'autre en mémoire.
private final class Relais: NSObject, WKScriptMessageHandler {
    weak var vers: PageVC?
    init(_ v: PageVC) { vers = v }
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) { vers?.userContentController(c, didReceive: m) }
}
