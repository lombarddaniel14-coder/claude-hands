import QtQuick
import QtQuick.Window

// A character drawn from your own pictures instead of the Claude guy (see docs/characters.md): a head,
// a torso and a hand, one picture pixel per cell, scaled up crisp; face pictures laid over the head for
// blinks, moods and talking. It takes the same inputs as the Mascot. Everything moves in whole cells,
// the way real pixel-art animation does: animations drive a number, the picture shows it rounded.
Item {
    id: root
    property var skin                 // character.json, plus "dir": the folder as a file URL ending in /
    property string mood: "idle"
    property real level: 0
    property real lookX: 0
    property real lookY: 0
    property bool talking: false
    property bool active: true
    property real s: 84
    property int paperLines: 2
    property real timerEnd: 0           // the timer she holds up (ms since 1970), 0 = none
    property real timerTotal: 0
    property real timerLeftMs: -1
    property bool timerDone: false
    property bool watchBusy: false      // watch mode: a look is on its way to Claude

    readonly property real dpr: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
    // one cell in whole screen pixels, so every cell is the same size and edges stay sharp
    readonly property real u: Math.max(2, Math.round(s / (skin.cell_per_size || 21) * dpr)) / dpr
    readonly property int cols: skin.cells[0]
    readonly property int rows: skin.cells[1]
    readonly property int shown: skin.shown_rows || rows
    readonly property int pad: 3                       // room above her head for emotes and hops
    width: cols * u
    height: (shown + pad) * u
    readonly property real emoteX: (skin.emote ? skin.emote[0] : cols - 8) * u
    readonly property real emoteY: ((skin.emote ? skin.emote[1] : 1) + pad) * u

    function file(name) { return name ? skin.dir + name : "" }
    function has(group, name) { return !!(skin[group] && skin[group][name]) }

    // ------------------------------------------------------------------ what shows on her face ---
    property bool greeting: false      // the wave: hand up, a wink, tongue out
    property bool blinking: false
    readonly property bool handUp: greeting || mood === "idle" || mood === "happy" || mood === "love"
                                   || mood === "excited" || mood === "laughing" || mood === "alarm"
    readonly property string eyesWanted: mood === "sleepy" ? "closed"
                                       : (mood === "happy" || mood === "love" || mood === "laughing") ? "happy"
                                       : (mood === "typing" || mood === "notes" || mood === "sorry" || mood === "thinking") ? "half"
                                       : mood === "confused" ? "wink"
                                       : ""
    readonly property string eyes: blinking ? "closed" : greeting ? "wink" : eyesWanted
    readonly property bool canBlink: eyesWanted === "" || eyesWanted === "half" || eyesWanted === "wink"
    readonly property var talkCycle: ["open", "mid", "flat", "open", "smile", "mid", "o"]
    property int talkFrame: 0
    readonly property string mouth: talking ? talkCycle[talkFrame % talkCycle.length]
                                  : greeting || mood === "idle" ? ""          // the picture's own mouth
                                  : ({ "listening": "o", "thinking": "flat", "working": "flat", "typing": "flat",
                                       "happy": "open", "love": "smile", "excited": "grin", "laughing": "grin",
                                       "sorry": "frown", "confused": "wavy", "sleepy": "o", "notes": "smile",
                                       "watching": "flat", "timer": "smile", "alarm": "grin" })[mood] || ""

    // ------------------------------------------------------------------ whole-cell offsets ---
    property real hopC: 0
    property real shakeC: 0
    property real handPumpC: 0
    property real penC: 0
    property int dip: 0                                 // breathing: the head sinks one cell
    readonly property real handDropC: handUp ? 0 : shown - (skin.hand_top_row || 0) + 1
    property real handC: handDropC
    Behavior on handC { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
    readonly property real perkC: mood === "listening" ? -Math.min(1, level * 2.4) : 0
    readonly property real leanC: Math.abs(lookX) > 0.55 ? (lookX > 0 ? 1 : -1) : 0
    property real scanC: 0                              // watch mode: the glass sweeps across, a cell at a time
    readonly property bool showTimer: (timerEnd > 0 || timerDone) && mood !== "typing"

    function react(name) {
        if (!active) return
        if (name === "hop") hopAnim.restart()
        else if (name === "bighop") { hopAnim.restart(); hop2.start() }
        else if (name === "nod") nodAnim.restart()
        else if (name === "wave") { greeting = true; greetEnd.restart(); pumpAnim.restart() }
        else if (name === "shake") shakeAnim.restart()
        else if (name === "perk") perkAnim.restart()
        else if (name === "blink") { if (canBlink) blinkAnim.restart() }
        else if (name === "scribble") { scribbleAnim.restart(); paperLines = paperLines >= 5 ? 1 : paperLines + 1 }
    }

    component Cells: Image {
        width: root.cols * root.u
        height: root.rows * root.u
        smooth: false
        mipmap: false
        cache: true
        fillMode: Image.Stretch
        visible: source != ""
    }

    // ------------------------------------------------------------------ her ---
    Item {
        id: body
        x: Math.round(root.shakeC + root.leanC) * root.u
        y: (root.pad + Math.round(root.hopC + root.perkC)) * root.u
        width: root.cols * root.u
        height: root.shown * root.u
        clip: true                                      // the picture ends at its bottom edge

        Item {
            id: head
            y: root.dip * root.u
            width: parent.width
            height: root.rows * root.u
            Cells { source: root.file(root.skin.layers.head) }
            Cells { source: root.eyes && root.has("eyes", root.eyes) ? root.file(root.skin.eyes[root.eyes]) : "" }
            Cells { source: root.mouth && root.has("mouths", root.mouth) ? root.file(root.skin.mouths[root.mouth]) : "" }

            // note-taker: glasses
            Item {
                visible: root.mood === "notes" && !!root.skin.glasses
                readonly property real line: Math.max(1, Math.round(root.u * 0.5 * root.dpr)) / root.dpr
                readonly property color frame: "#2A1F28"
                Repeater {
                    model: root.skin.glasses || []
                    Rectangle {
                        required property var modelData
                        x: modelData[0] * root.u; y: modelData[1] * root.u
                        width: modelData[2] * root.u; height: modelData[3] * root.u
                        color: Qt.rgba(1, 1, 1, 0.16)
                        border.width: parent.line
                        border.color: parent.frame
                    }
                }
                Rectangle {
                    readonly property var b: root.skin.glasses_bridge || [0, 0, 0]
                    x: b[0] * root.u; y: b[1] * root.u; width: b[2] * root.u; height: parent.line; color: parent.frame
                }
                Repeater {
                    model: root.skin.glasses_arms || []
                    Rectangle {
                        required property var modelData
                        x: modelData[0] * root.u; y: modelData[1] * root.u
                        width: modelData[2] * root.u; height: parent.line; color: parent.frame
                    }
                }
            }

            // watch mode: a magnifying glass up to her eye, the eye twice as big inside it
            Magnifier {
                id: mag
                readonly property var at: root.skin.magnifier || [14, 12]      // the glass's top-left cell
                visible: root.mood === "watching"
                big: true
                unit: root.u
                rim: (root.skin.colors || {}).line || "#2A1F28"
                x: (at[0] + Math.round(root.scanC)) * root.u
                y: at[1] * root.u
                Item {
                    // the head again, at 2x, so her eye looks big through the glass; it stays centred on
                    // her eye (magnify_center, in cells) while the glass sweeps
                    readonly property var c: root.skin.magnify_center || [mag.at[0] + 1 + mag.glassCells / 2, mag.at[1] + 1 + mag.glassCells / 2]
                    readonly property real cx: c[0] * root.u
                    readonly property real cy: c[1] * root.u
                    x: -cx * 2 + mag.glassCells / 2 * root.u
                    y: -cy * 2 + mag.glassCells / 2 * root.u
                    width: root.cols * root.u * 2
                    height: root.rows * root.u * 2
                    Image { anchors.fill: parent; smooth: false; mipmap: false; source: root.file(root.skin.layers.head) }
                    Image { anchors.fill: parent; smooth: false; mipmap: false; visible: source != ""
                            source: root.eyes && root.has("eyes", root.eyes) ? root.file(root.skin.eyes[root.eyes]) : "" }
                }
            }
        }
        Cells { source: root.file(root.skin.layers.torso) }
        Item {
            id: hand
            y: Math.round(root.handC + root.handPumpC) * root.u
            width: parent.width
            height: root.rows * root.u
            visible: y < body.height
            Cells { source: root.file(root.skin.layers.hand) }
        }

        // note-taker: a sheet of paper held up in front, filling line by line, and a pen
        Item {
            readonly property var p: root.skin.paper || [0, 0, 0, 0]
            visible: root.mood === "notes" && !!root.skin.paper && !root.showTimer
            x: p[0] * root.u; y: p[1] * root.u; width: p[2] * root.u; height: p[3] * root.u
            Rectangle { x: root.u * 0.5; y: root.u * 0.5; width: parent.width; height: parent.height; color: Qt.rgba(0, 0, 0, 0.22) }
            Rectangle { anchors.fill: parent; color: "#FBF8F1" }
            Rectangle { width: parent.width; height: Math.max(1, root.u * 0.5); color: "#E9E1D2" }
            Repeater {
                model: 5
                Rectangle {
                    required property int index
                    x: root.u
                    y: root.u * (1.4 + index * 1.0)
                    width: index < root.paperLines ? root.u * (index % 2 ? 5.0 : 6.6) : 0
                    height: Math.max(1, Math.round(root.u * 0.5 * root.dpr) / root.dpr)
                    color: "#7D8FA8"
                    Behavior on width { NumberAnimation { duration: 260 } }
                }
            }
        }
        Pixel {
            readonly property var p: root.skin.pen || [0, 0]
            visible: root.mood === "notes" && !!root.skin.pen
            unit: root.u
            x: (p[0] + Math.round(root.penC)) * root.u
            y: p[1] * root.u
            color: "#2E5BDB"
            rows: ["...XX", "..XXX", ".XXX.", "XXX..", "XX..."]
        }

        // typing: a keyboard in front, a key lighting up under her fingers
        Item {
            id: keyboard
            readonly property var k: root.skin.keyboard || [0, 0, 0, 0]
            visible: opacity > 0 && !!root.skin.keyboard
            opacity: root.mood === "typing" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 140 } }
            x: k[0] * root.u; y: k[1] * root.u; width: k[2] * root.u; height: k[3] * root.u
            property int lit: 0
            Rectangle { anchors.fill: parent; color: "#3B4048" }
            Rectangle { width: parent.width; height: root.u * 0.5; color: "#5A616B" }
            Grid {
                x: root.u; y: root.u
                columns: Math.max(1, Math.floor((keyboard.width - root.u) / (root.u * 2)))
                spacing: root.u
                Repeater {
                    model: Math.max(1, Math.floor((keyboard.width - root.u) / (root.u * 2)))
                    Rectangle {
                        required property int index
                        width: root.u; height: root.u
                        color: index === keyboard.lit ? "#F7D774" : "#C9CDD2"
                    }
                }
            }
            Timer {
                interval: 95; repeat: true
                running: root.active && root.mood === "typing"
                onTriggered: keyboard.lit = Math.floor(Math.random() * 9)
            }
        }

        // the timer, held up in front of her (two thumbs on its edges)
        Item {
            id: timerHeld
            readonly property var at: root.skin.timer || [(root.cols - 9) / 2, root.shown - 7.85]
            readonly property var col: root.skin.colors || {}
            visible: root.showTimer
            x: at[0] * root.u
            y: (at[1] + (root.mood === "alarm" ? Math.round(root.hopC) : 0)) * root.u
            width: board.width; height: board.height
            TimerBoard {
                id: board
                unit: root.u
                endMs: root.timerEnd
                totalMs: root.timerTotal
                fixedLeftMs: root.timerLeftMs
                done: root.timerDone
                active: root.active
                ink: timerHeld.col.line || "#2A1F28"
            }
            Repeater {
                model: timerHeld.col.skin ? [-0.5, 8.5] : []
                Rectangle {
                    required property var modelData
                    x: modelData * root.u
                    y: (board.knobH + 2.5) * root.u
                    width: root.u; height: root.u * 1.5
                    color: timerHeld.col.skin
                    border.width: Math.max(1, root.u * 0.4)
                    border.color: timerHeld.col.line || "#2A1F28"
                }
            }
        }
    }

    // ------------------------------------------------------------------ moving ---
    Timer {                         // breathing; faster when busy, quick bounces when she laughs
        interval: root.mood === "laughing" ? 170 : root.mood === "typing" ? 240 : root.mood === "working" ? 430
                : root.mood === "sleepy" ? 1500 : root.mood === "thinking" ? 700 : 950
        repeat: true
        running: root.active && root.mood !== "listening"
        onTriggered: root.dip = 1 - root.dip
        onRunningChanged: if (!running) root.dip = 0
    }
    Timer {                         // a blink now and then; sometimes two
        id: blinker
        interval: 3200
        repeat: true
        running: root.active && root.canBlink
        onTriggered: { interval = 2600 + Math.random() * 3800; blinkAnim.restart() }
    }
    SequentialAnimation {
        id: blinkAnim
        PropertyAction { target: root; property: "blinking"; value: true }
        PauseAnimation { duration: 110 }
        PropertyAction { target: root; property: "blinking"; value: false }
        ScriptAction { script: if (Math.random() < 0.2) blinkAgain.start() }
    }
    Timer { id: blinkAgain; interval: 160; onTriggered: blinkAnim.restart() }
    Timer {                         // talking: the mouth shapes change as the bubble is written
        interval: 115; repeat: true
        running: root.active && root.talking
        onTriggered: root.talkFrame = (root.talkFrame + 1 + Math.floor(Math.random() * 2)) % root.talkCycle.length
        onRunningChanged: if (!running) root.talkFrame = 0
    }
    Timer {                         // the peace sign, pumped now and then
        interval: 7000; repeat: true
        running: root.active && root.handUp && root.mood === "idle"
        onTriggered: { interval = 5500 + Math.random() * 6000; pumpAnim.restart() }
    }
    Timer { id: greetEnd; interval: 1500; onTriggered: root.greeting = false }
    Timer {                         // time's up: she waves, and keeps waving, until you click her
        interval: 2600; repeat: true; triggeredOnStart: true
        running: root.active && root.mood === "alarm"
        onTriggered: root.react("wave")
    }
    SequentialAnimation {           // watch mode: the glass sweeps left and right, quicker while a look is out
        running: root.active && root.mood === "watching"
        loops: Animation.Infinite
        NumberAnimation { target: root; property: "scanC"; to: -1.4; duration: root.watchBusy ? 500 : 1300; easing.type: Easing.InOutSine }
        PauseAnimation { duration: root.watchBusy ? 150 : 900 }
        NumberAnimation { target: root; property: "scanC"; to: 1.4; duration: root.watchBusy ? 500 : 1300; easing.type: Easing.InOutSine }
        PauseAnimation { duration: root.watchBusy ? 150 : 1100 }
        onRunningChanged: if (!running) root.scanC = 0
    }
    SequentialAnimation {
        id: pumpAnim
        loops: 2
        NumberAnimation { target: root; property: "handPumpC"; to: -1; duration: 70 }
        PauseAnimation { duration: 70 }
        NumberAnimation { target: root; property: "handPumpC"; to: 0; duration: 90 }
        PauseAnimation { duration: 80 }
    }
    SequentialAnimation {
        id: hopAnim
        NumberAnimation { target: root; property: "hopC"; to: -3.4; duration: 180; easing.type: Easing.OutQuad }
        NumberAnimation { target: root; property: "hopC"; to: 0; duration: 200; easing.type: Easing.InQuad }
        NumberAnimation { target: root; property: "hopC"; to: -1; duration: 70 }
        NumberAnimation { target: root; property: "hopC"; to: 0; duration: 90 }
    }
    Timer { id: hop2; interval: 700; onTriggered: hopAnim.restart() }
    SequentialAnimation {
        id: nodAnim
        loops: 2
        PropertyAction { target: root; property: "dip"; value: 1 }
        PauseAnimation { duration: 130 }
        PropertyAction { target: root; property: "dip"; value: 0 }
        PauseAnimation { duration: 110 }
    }
    SequentialAnimation {
        id: shakeAnim
        loops: 2
        PropertyAction { target: root; property: "shakeC"; value: -1 }
        PauseAnimation { duration: 60 }
        PropertyAction { target: root; property: "shakeC"; value: 1 }
        PauseAnimation { duration: 60 }
        PropertyAction { target: root; property: "shakeC"; value: 0 }
        PauseAnimation { duration: 40 }
    }
    SequentialAnimation {
        id: perkAnim
        NumberAnimation { target: root; property: "hopC"; to: -1; duration: 80 }
        PauseAnimation { duration: 140 }
        NumberAnimation { target: root; property: "hopC"; to: 0; duration: 100 }
    }
    SequentialAnimation {
        id: scribbleAnim
        loops: 2
        PropertyAction { target: root; property: "penC"; value: -1 }
        PauseAnimation { duration: 90 }
        PropertyAction { target: root; property: "penC"; value: 0 }
        PauseAnimation { duration: 90 }
    }
}
