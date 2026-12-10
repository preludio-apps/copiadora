import CopiadoraUI
import SwiftUI

@main
struct CopiadoraReviewApp: App {
    var body: some Scene {
        WindowGroup("Copiadora Ink Review") {
            InkReviewView(model: sharedReviewModel)
        }
    }
}
