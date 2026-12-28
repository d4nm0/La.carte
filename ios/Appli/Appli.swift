import UIKit

@main final class Appli: UIResponder, UIApplicationDelegate {
    func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool { true }
    func application(_ a: UIApplication, configurationForConnecting s: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let c = UISceneConfiguration(name: nil, sessionRole: s.role); c.delegateClass = Scene.self; return c
    }
}

final class Scene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ s: UIScene, willConnectTo: UISceneSession, options o: UIScene.ConnectionOptions) {
        guard let s = s as? UIWindowScene else { return }
        let w = UIWindow(windowScene: s), p = PageVC()
        w.tintColor = UIColor(red: 0.110, green: 0.408, blue: 0.306, alpha: 1)
        if let u = o.urlContexts.first?.url ?? o.userActivities.first?.webpageURL { p.depart = PageVC.adresse(u) ?? p.depart }
        w.rootViewController = p; w.makeKeyAndVisible(); window = w
    }
    private var page: PageVC? { window?.rootViewController as? PageVC }
    func scene(_ s: UIScene, openURLContexts c: Set<UIOpenURLContext>) { if let u = c.first?.url { page?.ouvre(u) } }
    func scene(_ s: UIScene, continue a: NSUserActivity) { if let u = a.webpageURL { page?.ouvre(u) } }
}
