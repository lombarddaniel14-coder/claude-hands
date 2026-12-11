pragma Singleton
import QtQuick

// Every colour, face and timing in one place. Warm graphite glass (it has to read on a projector
// wall as well as a laptop), Claude's coral for the moments Claude is listening or working,
// green for done, amber for "didn't catch that".
QtObject {
    readonly property color bg: "#111214"
    readonly property color panel: "#17191C"
    readonly property color panel2: "#1D2024"
    readonly property color raised: "#272B30"
    readonly property color line: "#30353B"
    readonly property color ink: "#F3F1EC"
    readonly property color ink2: "#BDB8AF"
    readonly property color ink3: "#8A857D"
    readonly property color coral: "#E8865F"
    readonly property color coralDeep: "#B9643F"
    readonly property color coralInk: "#2A1006"
    readonly property color amber: "#F2C14E"
    readonly property color good: "#5CCFA2"
    readonly property color bad: "#F07272"
    readonly property color glass: "#F7141518"     // nearly solid: it must read on a bright projected wall

    readonly property string display: "Bahnschrift"
    readonly property string body: "Segoe UI Variable Text"
    readonly property string mono: "Cascadia Mono"

    readonly property int r: 10
    readonly property int rBig: 16

    property bool reduce: false
    function ms(n) { return reduce ? 0 : n }
    readonly property int fast: 130
    readonly property int base: 240
    readonly property int slow: 480
}
