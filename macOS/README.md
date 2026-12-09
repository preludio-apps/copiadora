# macOS/

The SwiftUI application (Phase 4). Not started.

## Intended structure

```
macOS/
└── Copiadora/
    ├── App/            entry point, windows, menus
    ├── Import/         drag-and-drop, PDF/image selection
    ├── Review/         original vs recognised, overlay, warnings
    ├── Correction/     note/rhythm edits, approval flow
    ├── Export/         MusicXML save, open in MuseScore
    └── Engine/         bundled engine process + JSON protocol
```

## Boundary

The app never performs recognition itself. It launches the bundled engine and
exchanges structured JSON. That keeps the engine portable and replaceable.

## Packaging notes

- Bundle a private Python runtime and the engine; users install nothing.
- Code-signing is optional for the first public build; document the Gatekeeper
  "right-click → Open" step.
- Ship third-party licence notices inside the app bundle.
