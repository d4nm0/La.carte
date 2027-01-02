import SwiftUI
import WidgetKit

extension Color {
    static let marque = Color(red: 0.110, green: 0.408, blue: 0.306)
    static let fondWidget = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(red: 0.10, green: 0.125, blue: 0.19, alpha: 1) : .white })
    static let douxWidget = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(red: 0.16, green: 0.19, blue: 0.27, alpha: 1) : UIColor(red: 0.95, green: 0.957, blue: 0.973, alpha: 1) })
}

extension View {
    @ViewBuilder func fond() -> some View {
        if #available(iOS 17, *) { containerBackground(Color.fondWidget, for: .widget) } else { padding().background(Color.fondWidget) }
    }
}

/// Barre de recherche, Maison, Travail et trois envies.
struct VueRecherche: View {
    var petit = false
    private struct Rond: Identifiable { let id: String, nom: String, icone: String, couleur: Color, q: (String, String) }
    private let ronds = [
        Rond(id: "Maison", nom: mot("Maison", "Home"), icone: "house.fill", couleur: Color(red: 0.35, green: 0.40, blue: 0.49), q: ("aller", "maison")),
        Rond(id: "Travail", nom: mot("Travail", "Work"), icone: "briefcase.fill", couleur: Color(red: 0.35, green: 0.40, blue: 0.49), q: ("aller", "travail")),
        Rond(id: "Carburant", nom: mot("Carburant", "Fuel"), icone: "fuelpump.fill", couleur: Color(red: 0.776, green: 0.184, blue: 0.231), q: ("envie", "carburant")),
        Rond(id: "Pain", nom: mot("Pain", "Bakery"), icone: "basket.fill", couleur: Color(red: 0.66, green: 0.42, blue: 0), q: ("envie", "boulangerie")),
        Rond(id: "Borne", nom: mot("Borne", "Charger"), icone: "bolt.fill", couleur: .marque, q: ("envie", "borne"))]

    var body: some View {
        VStack(spacing: 14) {
            Link(destination: Lien.vers([("ouvre", "cherche")])) {
                HStack { Image(systemName: "magnifyingglass"); Text(petit ? mot("Chercher", "Search") : mot("Chercher un lieu, une adresse", "Search for a place or address")); Spacer(minLength: 0) }
                    .font(.system(size: 16)).foregroundStyle(Color.secondary).padding(.horizontal, 14).frame(height: 44)
                    .background(Color.douxWidget, in: Capsule())
            }
            if petit { Spacer(minLength: 0); Text("La Carte").font(.headline).foregroundStyle(Color.marque) } else {
                HStack(spacing: 0) {
                    ForEach(ronds) { r in
                        Link(destination: Lien.vers([r.q])) {
                            VStack(spacing: 5) {
                                Image(systemName: r.icone).font(.system(size: 18)).foregroundStyle(.white).frame(width: 44, height: 44).background(r.couleur, in: Circle())
                                Text(r.nom).font(.system(size: 12)).foregroundStyle(Color.primary).lineLimit(1).minimumScaleFactor(0.8)
                            }.frame(maxWidth: .infinity)
                        }
                    }
                }
            }
        }
    }
}

struct EtatCarburant: TimelineEntry {
    var date: Date
    var maison = true
    var fuel = mot("Gazole", "Diesel")
    var stations: [Station] = []
    var rate = false
}

/// Stations les moins chères autour de Maison.
struct VueCarburant: View {
    let e: EtatCarburant
    var lignes = 3

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .firstTextBaseline) {
                Text(mot("\(e.fuel) près de Maison", "\(e.fuel) near Home")).font(.system(size: 15, weight: .semibold)).lineLimit(1)
                Spacer(minLength: 4)
                if !e.stations.isEmpty { Text(e.date, style: .time).font(.system(size: 12)).foregroundStyle(Color.secondary) }
            }
            if e.stations.isEmpty {
                Spacer(minLength: 0)
                Text(!e.maison ? mot("Touchez ici pour définir Maison dans La Carte.", "Tap here to set Home in La Carte.") : e.rate ? mot("Prix indisponibles pour le moment. Vérifiez la connexion.", "Prices unavailable right now. Check your connection.") : mot("Aucun prix récent à moins de \(Prix.rayon) km de Maison.", "No recent price within \(Prix.rayon) km of Home."))
                    .font(.system(size: 14)).foregroundStyle(Color.secondary)
                Spacer(minLength: 0)
            } else {
                ForEach(e.stations.prefix(lignes)) { s in
                    Link(destination: s.lien) {
                        HStack(spacing: 10) {
                            Text(s.prixTexte).font(.system(size: 14, weight: .semibold).monospacedDigit())
                                .foregroundStyle(s.prix == e.stations[0].prix ? Color.white : Color.primary)
                                .padding(.horizontal, 8).padding(.vertical, 4)
                                .background(s.prix == e.stations[0].prix ? Color.marque : Color.douxWidget, in: RoundedRectangle(cornerRadius: 7))
                            VStack(alignment: .leading, spacing: 0) {
                                Text(s.nom).font(.system(size: 14, weight: .medium)).foregroundStyle(Color.primary).lineLimit(1)
                                Text(mot("\(s.ville), à \(s.distance)", "\(s.ville), \(s.distance) away")).font(.system(size: 12)).foregroundStyle(Color.secondary).lineLimit(1)
                            }
                            Spacer(minLength: 0)
                        }
                    }
                }
                Spacer(minLength: 0)
            }
        }
    }
}

/// Écran verrouillé pendant le guidage.
struct VueGuidage: View {
    let destination: String
    let s: GuidageAttributes.ContentState
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline) {
                if !s.distance.isEmpty { Text(s.distance).font(.system(size: 26, weight: .bold)) }
                Spacer()
                Text(mot("Vers \(destination)", "To \(destination)")).font(.system(size: 13)).lineLimit(1).opacity(0.8)
            }
            Text(s.consigne).font(.system(size: 17, weight: .medium)).lineLimit(2)
            Text(s.arrivee).font(.system(size: 14)).opacity(0.85).lineLimit(1)
        }.foregroundStyle(.white).padding(16)
    }
}
