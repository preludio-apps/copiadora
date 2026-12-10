// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "Copiadora",
    platforms: [.macOS(.v13)],
    targets: [
        .target(name: "CopiadoraUI", path: "Sources/CopiadoraUI"),
        .executableTarget(
            name: "CopiadoraReview",
            dependencies: ["CopiadoraUI"],
            path: "Sources/CopiadoraReview"
        ),
        .executableTarget(
            name: "CopiadoraApp",
            dependencies: ["CopiadoraUI"],
            path: "Sources/CopiadoraApp"
        )
    ]
)
