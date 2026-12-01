import Foundation

/// A mangabrain:// link, parsed. The routes match the Android app's
/// DeepLink (android/.../data/DeepLink.kt) and docs/DEEPLINKS.md, so one
/// link opens the same screen on either phone:
///
///     mangabrain://title/21              recommendations for title 21
///     mangabrain://search?q=dune         title search
///     mangabrain://describe?q=...        description search
///     mangabrain://browse                browse with the saved filters
///     mangabrain://foryou                the For you feed
///     mangabrain://random                Surprise me
///     mangabrain://mix?ids=1,2,3         recommendations blending those titles
///     mangabrain://discover | filters | mix | settings   open that tab
///     mangabrain://server?url=http://... use that server (asks first)
///
/// Every route but server takes ?medium= to switch the medium first.
enum DeepLink: Equatable {
    case title(Int)
    case search(String)
    case describe(String)
    case browse
    case forYou
    case random
    case mix([Int])
    case tab(AppTab)
    case server(String)

    static let scheme = "mangabrain"

    /// The link, and the medium it asks for (nil to keep the current one).
    @MainActor
    static func parse(_ url: URL) -> (link: DeepLink, medium: String?)? {
        guard url.scheme?.lowercased() == scheme,
              let components = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return nil }
        // mangabrain://title/21 has "title" as its host; mangabrain:///title/21
        // has it as the first path segment. Both are read the same way.
        let parts = ([components.host ?? ""] + components.path.split(separator: "/").map(String.init))
            .filter { !$0.isEmpty }
        func query(_ name: String) -> String? {
            let value = components.queryItems?.first { $0.name == name }?.value?.trimmed
            return value?.isEmpty == false ? value : nil
        }
        let known = Set(Filters.mediumLabels.map(\.key))
        let medium = query("medium")?.lowercased()
        let pickedMedium = medium.flatMap { known.contains($0) ? $0 : nil }
        guard let route = parts.first?.lowercased() else { return (.tab(.discover), pickedMedium) }
        let arg = parts.count > 1 ? parts[1] : nil

        let link: DeepLink?
        switch route {
        case "title", "media", "recommend":
            link = (arg ?? query("id")).flatMap { Int($0) }.map { DeepLink.title($0) }
        case "search":
            link = query("q").map { DeepLink.search($0) }
        case "describe":
            link = query("q").flatMap { $0.count >= DiscoverModel.minDescription ? DeepLink.describe($0) : nil }
        case "browse": link = .browse
        case "foryou", "for-you": link = .forYou
        case "random", "surprise": link = .random
        case "mix":
            var ids: [Int] = []
            for piece in (query("ids") ?? "").split(separator: ",") {
                if let id = Int(piece.trimmingCharacters(in: .whitespaces)), !ids.contains(id) { ids.append(id) }
            }
            link = .mix(Array(ids.prefix(AppModel.mixMax)))
        case "discover": link = .tab(.discover)
        case "filters": link = .tab(.filters)
        case "settings": link = .tab(.settings)
        case "server":
            // Only a web address: a link must never smuggle in a token.
            link = query("url").flatMap { url in
                let lower = url.lowercased()
                return lower.hasPrefix("http://") || lower.hasPrefix("https://") ? DeepLink.server(url) : nil
            }
        default: link = nil
        }
        guard let link else { return nil }
        if case .server = link { return (link, nil) }
        return (link, pickedMedium)
    }
}
