import ActivityKit
import SwiftUI
import WidgetKit

@main struct Lot: WidgetBundle {
    var body: some Widget { WidgetRecherche(); WidgetCarburant(); WidgetGuidage() }
}

struct Fixe: TimelineEntry { let date: Date }
struct SourceFixe: TimelineProvider {
    func placeholder(in c: Context) -> Fixe { Fixe(date: Date()) }
    func getSnapshot(in c: Context, completion f: @escaping (Fixe) -> Void) { f(Fixe(date: Date())) }
    func getTimeline(in c: Context, completion f: @escaping (Timeline<Fixe>) -> Void) { f(Timeline(entries: [Fixe(date: Date())], policy: .never)) }
}

struct WidgetRecherche: Widget {
    struct Vue: View {
        @Environment(\.widgetFamily) var taille
        var body: some View { VueRecherche(petit: taille == .systemSmall).widgetURL(Lien.vers([("ouvre", "cherche")])).fond() }
    }
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "recherche", provider: SourceFixe()) { _ in Vue() }
            .configurationDisplayName(mot("Recherche et raccourcis", "Search and shortcuts")).description(mot("Chercher, rentrer à la maison, trouver du carburant, du pain ou une borne.", "Search, get home, find fuel, a bakery or a charger."))
            .supportedFamilies([.systemSmall, .systemMedium])
    }
}

struct SourceCarburant: TimelineProvider {
    func placeholder(in c: Context) -> EtatCarburant { EtatCarburant(date: Date()) }
    func getSnapshot(in c: Context, completion f: @escaping (EtatCarburant) -> Void) { Task { f(await lit()) } }
    func getTimeline(in c: Context, completion f: @escaping (Timeline<EtatCarburant>) -> Void) {
        Task { let e = await lit(); f(Timeline(entries: [e], policy: .after(Date().addingTimeInterval(e.rate ? 1800 : 3 * 3600)))) }
    }
    private func lit() async -> EtatCarburant {
        let r = Reglages.lus()
        guard r.maison != nil else { return EtatCarburant(date: Date(), maison: false) }
        do { return EtatCarburant(date: Date(), fuel: r.fuelNom, stations: try await Prix.lit(r)) } catch { return EtatCarburant(date: Date(), fuel: r.fuelNom, rate: true) }
    }
}

struct WidgetCarburant: Widget {
    struct Vue: View {
        @Environment(\.widgetFamily) var taille
        let e: EtatCarburant
        var body: some View { VueCarburant(e: e, lignes: taille == .systemLarge ? 7 : 2).widgetURL(Lien.vers([e.maison ? ("envie", "carburant") : ("aller", "maison")])).fond() }
    }
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "carburant", provider: SourceCarburant()) { Vue(e: $0) }
            .configurationDisplayName(mot("Prix du carburant", "Fuel prices")).description(mot("Les stations les moins chères autour de Maison.", "The cheapest stations around Home."))
            .supportedFamilies([.systemMedium, .systemLarge])
    }
}

struct WidgetGuidage: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: GuidageAttributes.self) { c in
            VueGuidage(destination: c.attributes.destination, s: c.state).activityBackgroundTint(.marque).activitySystemActionForegroundColor(.white)
        } dynamicIsland: { c in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) { Text(c.state.distance).font(.title2.bold()) }
                DynamicIslandExpandedRegion(.trailing) { Image(systemName: "location.north.fill").foregroundStyle(.green) }
                DynamicIslandExpandedRegion(.bottom) { VStack(alignment: .leading) { Text(c.state.consigne).lineLimit(2); Text(c.state.arrivee).font(.footnote).foregroundStyle(.secondary) }.frame(maxWidth: .infinity, alignment: .leading) }
            } compactLeading: { Image(systemName: "location.north.fill").foregroundStyle(.green) }
              compactTrailing: { Text(c.state.distance).monospacedDigit() }
              minimal: { Image(systemName: "location.north.fill").foregroundStyle(.green) }
        }
    }
}
