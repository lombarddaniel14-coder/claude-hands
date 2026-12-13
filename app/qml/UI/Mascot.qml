import QtQuick
import UI

// The little guy, as 2D pixel art: an 8-wide coral body, two square eyes, an arm out each side and
// four legs. Everything he does is driven by `mood`, `level` (your voice), `lookX/lookY` (where he
// looks, -1..1), `talking` (his mouth moves while his bubble is written) and one-off reactions
// through react(name). Nothing animates while he is still, so sitting on screen costs nothing.
//
//   grid (12 x 8 pixels):    . . X X X X X X X X . .
//                            . . X E X X X X E X . .
//                            A A X X X X X X X X A A
//                            A A X X X X X X X X A A
//                            . . X X X X X X X X . .
//                            . . X X X X X X X X . .
//                            . . L . L . . L . L . .
//                            . . L . L . . L . L . .
Item {
    id: root
    property string mood: "idle"   // idle listening thinking working typing happy love excited laughing sorry confused sleepy notes
                                   // watching (magnifying glass) timer (holding the timer up) alarm (time's up: waving)
    property real level: 0
    property real lookX: 0
    property real lookY: 0
    property bool talking: false
    property real s: 84            // body width in px (8 pixels)
    property bool active: true     // false while hidden: no animation runs
    property string emote: ""      // heart music question sweat sparkle pencil zzz bang
    property var skin: null        // a character made from your own pictures (character.json); null = him
    property real timerEnd: 0      // ms since 1970; 0 = no timer
    property real timerTotal: 0
    property real timerLeftMs: -1  // >= 0: the timer shows this (the README video), not the clock
    property bool timerDone: false
    property int watchUnread: 0    // watch mode spotted something: a "!" stays over the head until it is read
    property bool watchBusy: false
    readonly property bool isChar: !!skin
    readonly property bool claudeOn: active && !isChar
    readonly property Item chara: charLoader.item
    readonly property real u: Math.max(3, Math.round(s / 10.5))  // one pixel, in whole screen pixels so edges stay crisp (Medium: 8 px)
    width: isChar && chara ? chara.width : u * 14
    height: isChar && chara ? chara.height : u * 14

    readonly property color coral: "#EE6D50"
    readonly property color coralHi: "#F6896E"
    readonly property color coralLo: "#CB553B"
    readonly property color ink: "#17120F"
    readonly property bool happyEyes: mood === "happy" || mood === "love" || mood === "laughing" || mood === "excited" || mood === "alarm"
    readonly property bool watching: mood === "watching"
    readonly property bool showTimer: (timerEnd > 0 || timerDone) && mood !== "typing"
    property real scanX: 0
    readonly property real effLookX: mood === "thinking" ? -0.35 : mood === "typing" ? 0 : watching ? scanX * 0.3 : lookX * 0.35
    readonly property real effLookY: mood === "thinking" ? -0.3 : mood === "typing" || mood === "notes" ? 0.3 : lookY * 0.3
    readonly property bool taking: mood === "notes"                  // note-taker: glasses, paper and pen
    property int paperLines: 2
    property real penX: 0
    // how far each arm is raised (negative = up, in pixels)
    readonly property real armBase: mood === "listening" ? -0.35 - level * 1.1
                                  : mood === "excited" ? -1.2
                                  : mood === "sorry" || mood === "sleepy" ? 0.7
                                  : mood === "notes" || mood === "timer" ? 0.9
                                  : 0
    property real waveArm: 0
    property real tapL: 0
    property real tapR: 0

    signal blinkNow()

    function react(name) {
        if (!active) return
        if (isChar) { if (chara) chara.react(name); return }
        if (name === "hop") hopAnim.restart()
        else if (name === "bighop") { hopAnim.restart(); hop2.start() }
        else if (name === "nod") nodAnim.restart()
        else if (name === "wave") waveAnim.restart()
        else if (name === "shake") shakeAnim.restart()
        else if (name === "perk") perkAnim.restart()
        else if (name === "blink") root.blinkNow()
        else if (name === "scribble") { scribbleAnim.restart(); paperLines = paperLines >= 5 ? 1 : paperLines + 1 }
    }

    // ------------------------------------------------------------- a character ---
    Loader {
        id: charLoader
        active: root.isChar
        sourceComponent: CharacterSprite {
            skin: root.skin
            s: root.s
            mood: root.mood
            level: root.level
            lookX: root.lookX
            lookY: root.lookY
            talking: root.talking
            active: root.active
            timerEnd: root.timerEnd
            timerTotal: root.timerTotal
            timerLeftMs: root.timerLeftMs
            timerDone: root.timerDone
            watchBusy: root.watchBusy
        }
    }

    // ------------------------------------------------------------------ shadow ---
    Rectangle {
        visible: !root.isChar
        width: root.u * 8 * (1 - (-hopY.y) / (root.u * 6))
        height: root.u * 0.6
        x: sprite.x + root.u * 6 - width / 2
        y: sprite.y + root.u * 8.25
        color: Qt.rgba(0, 0, 0, 0.2)
    }

    // ------------------------------------------------------------------ him ---
    Item {
        id: sprite
        visible: !root.isChar
        width: root.u * 12
        height: root.u * 8
        x: root.u
        y: root.u * 4.5
        transform: [
            Translate { id: hopY; y: 0 },
            Translate { id: shakeX; x: 0 },
            Scale { id: squash; origin.x: root.u * 6; origin.y: root.u * 8; xScale: 1; yScale: 1 }
        ]

        // legs (behind the body, so a lifted leg tucks under it)
        Repeater {
            model: [2, 4, 7, 9]
            PixBlock {
                u: root.u
                id: leg
                required property int modelData
                required property int index
                property real lift: 0
                x: modelData * root.u
                y: root.u * 6 + lift
                width: root.u
                height: root.u * 2
                SequentialAnimation on lift {
                    running: root.claudeOn && root.mood === "working"
                    loops: Animation.Infinite
                    PauseAnimation { duration: leg.index % 2 === 0 ? 0 : 150 }
                    NumberAnimation { to: -root.u * 0.45; duration: 150; easing.type: Easing.OutQuad }
                    NumberAnimation { to: 0; duration: 150; easing.type: Easing.InQuad }
                    onRunningChanged: if (!running) leg.lift = 0
                }
            }
        }
        // arms
        PixBlock {
            u: root.u
            id: armL
            x: 0
            y: root.u * 2 + root.armBase * root.u + root.tapL
            width: root.u * 2 + 1
            height: root.u * 2
            Behavior on y { NumberAnimation { duration: 90 } }
        }
        PixBlock {
            u: root.u
            id: armR
            x: root.u * 10 - 1
            y: root.u * 2 + (root.mood === "thinking" ? -1.0 : root.watching ? -0.6 : root.armBase) * root.u + root.waveArm + root.tapR
            width: root.u * 2 + 1
            height: root.u * 2
            Behavior on y { NumberAnimation { duration: 90 } }
        }
        // body
        PixBlock {
            u: root.u
            id: torso
            x: root.u * 2
            width: root.u * 8
            height: root.u * 6
        }

        // eyes
        Repeater {
            model: [3, 8]
            Item {
                id: eye
                required property int modelData
                required property int index
                readonly property bool small: root.mood === "sorry" || (root.mood === "confused" && index === 1)
                x: modelData * root.u + root.effLookX * root.u
                y: root.u + root.effLookY * root.u
                width: root.u
                height: root.u
                Behavior on x { NumberAnimation { duration: Theme.ms(140) } }
                Behavior on y { NumberAnimation { duration: Theme.ms(140) } }

                // open: a square; taller when listening; smaller when sorry
                Rectangle {
                    id: open
                    visible: !root.happyEyes && root.mood !== "sleepy"
                    readonly property real h: eye.small ? 0.65 : root.mood === "listening" ? 1.35 : 1.0
                    width: root.u * (eye.small ? 0.65 : 1.0)
                    height: root.u * h * lid.f
                    x: (root.u - width) / 2
                    y: root.u * (1.0 - h) + root.u * h * (1 - lid.f) / 2 + (eye.small ? root.u * 0.2 : 0)
                    color: root.ink
                    QtObject { id: lid; property real f: 1 }
                }
                // happy: a little pixel chevron ^
                Repeater {
                    model: root.happyEyes ? [[-0.2, 0.45], [0.3, 0.0], [0.8, 0.45]] : []
                    Rectangle {
                        required property var modelData
                        x: modelData[0] * root.u
                        y: modelData[1] * root.u
                        width: root.u * 0.5
                        height: root.u * 0.5
                        color: root.ink
                    }
                }
                // asleep: a flat line
                Rectangle {
                    visible: root.mood === "sleepy"
                    x: -root.u * 0.1
                    y: root.u * 0.6
                    width: root.u * 1.2
                    height: Math.max(2, root.u * 0.28)
                    color: root.ink
                }
                SequentialAnimation {
                    id: blinkOne
                    NumberAnimation { target: lid; property: "f"; to: 0.12; duration: 60 }
                    NumberAnimation { target: lid; property: "f"; to: 1; duration: 100 }
                }
                Connections { target: blinker; function onTriggered() { blinkOne.restart() } }
                Connections { target: root; function onBlinkNow() { blinkOne.restart() } }
            }
        }

        // mouth: only when he talks, listens, or laughs (he has none at rest, like the original)
        Rectangle {
            id: mouth
            property bool flap: false
            readonly property real open: root.talking ? (flap ? 0.7 : 0.25)
                                       : root.mood === "laughing" ? 0.7
                                       : root.mood === "listening" ? 0.45
                                       : 0
            visible: open > 0
            width: root.u * (root.mood === "listening" && !root.talking ? 1 : 2)
            height: root.u * open
            x: root.u * 6 - width / 2 + root.effLookX * root.u
            y: root.u * 2.35
            color: root.ink
            Timer {
                interval: 110; repeat: true
                running: root.claudeOn && root.talking
                onTriggered: mouth.flap = !mouth.flap
                onRunningChanged: if (!running) mouth.flap = false
            }
        }

        // note-taker: square pixel glasses
        Item {
            visible: root.taking
            Repeater {
                model: [3, 8]
                Rectangle {
                    required property int modelData
                    x: (modelData - 0.45) * root.u
                    y: root.u * 0.55 + root.effLookY * root.u * 0.4
                    width: root.u * 1.9
                    height: root.u * 1.9
                    color: Qt.rgba(1, 1, 1, 0.14)
                    border.width: Math.max(2, root.u * 0.3)
                    border.color: "#1B1310"
                }
            }
            Rectangle {      // the bridge
                x: root.u * 4.4; y: root.u * 1.25 + root.effLookY * root.u * 0.4
                width: root.u * 3.15; height: Math.max(2, root.u * 0.3); color: "#1B1310"
            }
            Rectangle {      // the arms of the glasses, toward his "ears"
                x: root.u * 2.0; y: root.u * 1.05 + root.effLookY * root.u * 0.4
                width: root.u * 0.6; height: Math.max(2, root.u * 0.3); color: "#1B1310"
            }
            Rectangle {
                x: root.u * 9.4; y: root.u * 1.05 + root.effLookY * root.u * 0.4
                width: root.u * 0.6; height: Math.max(2, root.u * 0.3); color: "#1B1310"
            }
        }

        // note-taker: a sheet of paper held in front of him, filling up line by line
        Item {
            id: paper
            visible: root.taking && !root.showTimer
            x: root.u * 3.2
            y: root.u * 3.3
            width: root.u * 5.6
            height: root.u * 3.9
            Rectangle { x: root.u * 0.2; y: root.u * 0.2; width: parent.width; height: parent.height; color: Qt.rgba(0, 0, 0, 0.18) }
            Rectangle { anchors.fill: parent; color: "#FBF8F1" }
            Rectangle { width: parent.width; height: Math.max(1, root.u * 0.18); color: "#E9E1D2" }
            Repeater {
                model: 5
                Rectangle {
                    required property int index
                    x: root.u * 0.5
                    y: root.u * (0.7 + index * 0.62)
                    width: index < root.paperLines ? root.u * (index % 2 ? 3.6 : 4.5) : 0
                    height: Math.max(1, root.u * 0.22)
                    color: "#7D8FA8"
                    Behavior on width { NumberAnimation { duration: 260 } }
                }
            }
        }
        // and a pen in his hand
        Pixel {
            id: pen
            visible: root.taking
            unit: Math.max(2, root.u * 0.42)
            x: root.u * 7.7 + root.penX
            y: root.u * 4.2
            color: "#2E5BDB"
            rows: ["......XX", ".....XXX", "....XXX.", "...XXX..", "..XXX...", ".XXX....", "XX......", "X......."]
        }

        // the timer, held up in front of him
        TimerBoard {
            visible: root.showTimer
            unit: root.u * 0.62
            x: root.u * 3.2
            y: root.u * 3.0
            endMs: root.timerEnd
            totalMs: root.timerTotal
            fixedLeftMs: root.timerLeftMs
            done: root.timerDone
            active: root.active
            ink: "#1B1310"
        }
        // watch mode: a magnifying glass up to his right eye, the eye big inside it, sweeping as he looks around
        Magnifier {
            id: mag
            visible: root.watching
            big: true
            unit: root.u * 0.4
            x: root.u * 7.1 + root.scanX * root.u * 0.45
            y: root.u * 0.1
            rim: "#1B1310"
            Rectangle {
                width: root.u * 1.4; height: width
                x: (mag.glass.width - width) / 2 - root.scanX * root.u * 0.3
                y: (mag.glass.height - height) / 2
                color: root.ink
            }
        }

        // keyboard while typing
        Item {
            id: keyboard
            x: root.u * 0.5
            y: root.u * 6.4
            width: root.u * 11
            height: root.u * 1.3
            opacity: root.mood === "typing" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.ms(140) } }
            Rectangle { anchors.fill: parent; color: "#3B4048" }
            Rectangle { width: parent.width; height: Math.max(1, root.u * 0.15); color: "#5A616B" }
            Row {
                x: root.u * 0.5
                y: root.u * 0.35
                spacing: root.u * 0.3
                Repeater {
                    model: 10
                    Rectangle { width: root.u * 0.7; height: root.u * 0.5; color: "#C9CDD2" }
                }
            }
        }
    }

    // ------------------------------------------------------------- emotes ---
    readonly property real emoteY0: isChar && chara ? chara.emoteY + chara.u : sprite.y - root.u * 1.2
    readonly property real emoteY1: isChar && chara ? chara.emoteY - chara.u * 2 : sprite.y - root.u * 3.6
    Pixel {
        id: emoteSprite
        unit: root.isChar && root.chara ? Math.max(2, Math.round(root.chara.u * 0.8)) : Math.max(2, Math.round(root.u * 0.42))
        x: root.isChar && root.chara ? root.chara.emoteX : sprite.x + root.u * 9.2
        y: root.emoteY1
        opacity: 0
        rows: ({
            "heart": [".XX.XX.", "XXXXXXX", "XXXXXXX", ".XXXXX.", "..XXX..", "...X..."],
            "music": ["..XXXX", "..X..X", "..X..X", "..X..X", "XXX.XX", "XXX.XX"],
            "question": [".XXX.", "X...X", "...X.", "..X..", "..X..", ".....", "..X.."],
            "sparkle": ["..X..", ".XXX.", "XXXXX", ".XXX.", "..X.."],
            "pencil": ["....XX", "...XXX", "..XXX.", ".XXX..", "XXX...", "X....."],
            "zzz": ["XXXX", "..X.", ".X..", "XXXX"],
            "bang": ["X", "X", "X", ".", "X"],
            "sweat": [".X.", "XXX", "XXX", ".X."]
        })[root.emote] || []
        color: ({ "heart": "#F0566E", "music": "#7FB8F0", "question": "#F2C14E", "sparkle": "#F7D774",
                  "pencil": "#F3F1EC", "zzz": "#B9C3F0", "bang": "#F2C14E", "sweat": "#8FD0F2" })[root.emote] || "white"
    }
    onEmoteChanged: if (active && emote) emoteAnim.restart()
    ParallelAnimation {
        id: emoteAnim
        SequentialAnimation {
            NumberAnimation { target: emoteSprite; property: "opacity"; from: 0; to: 1; duration: 120 }
            PauseAnimation { duration: 850 }
            NumberAnimation { target: emoteSprite; property: "opacity"; to: 0; duration: 380 }
        }
        NumberAnimation { target: emoteSprite; property: "y"; from: root.emoteY0; to: root.emoteY1
                          duration: 1350; easing.type: Easing.OutCubic }
    }
    // watch mode spotted something: a "!" bobs over the head until you click to read it
    Item {
        id: bang
        readonly property real cell: root.isChar && root.chara ? Math.max(2, Math.round(root.chara.u * 0.8)) : Math.max(2, Math.round(root.u * 0.42))
        visible: root.watchUnread > 0
        x: (root.isChar && root.chara ? root.chara.emoteX : sprite.x + root.u * 9.2) - cell
        y: root.emoteY1 + bob
        property real bob: 0
        Pixel { unit: bang.cell; color: "#2A1F28"; rows: [".XX.", "XXXX", "XXXX", "XXXX", "XXXX", "XXXX", ".XX."] }   // outline
        Pixel { unit: bang.cell; x: bang.cell; y: bang.cell; color: "#F7C948"; rows: ["XX", "XX", "XX", "..", "XX"] }
        SequentialAnimation on bob {
            running: root.active && bang.visible
            loops: Animation.Infinite
            NumberAnimation { to: -bang.cell; duration: 380; easing.type: Easing.OutQuad }
            NumberAnimation { to: 0; duration: 380; easing.type: Easing.InQuad }
            PauseAnimation { duration: 900 }
        }
    }
    Timer {        // time's up: he waves, and keeps waving, until you click him
        interval: 2600; repeat: true; triggeredOnStart: true
        running: root.claudeOn && root.mood === "alarm"
        onTriggered: { waveAnim.restart(); hopAnim.restart() }
    }
    SequentialAnimation {        // watch mode: the glass sweeps left and right
        running: root.claudeOn && root.watching
        loops: Animation.Infinite
        NumberAnimation { target: root; property: "scanX"; to: -1; duration: root.watchBusy ? 450 : 1200; easing.type: Easing.InOutSine }
        PauseAnimation { duration: root.watchBusy ? 120 : 800 }
        NumberAnimation { target: root; property: "scanX"; to: 1; duration: root.watchBusy ? 450 : 1200; easing.type: Easing.InOutSine }
        PauseAnimation { duration: root.watchBusy ? 120 : 1000 }
        onRunningChanged: if (!running) root.scanX = 0
    }
    Timer {        // asleep: a z now and then (only while asleep, so idle costs nothing)
        interval: 5000; repeat: true
        running: root.active && root.mood === "sleepy"
        onTriggered: { root.emote = ""; root.emote = "zzz" }
    }

    // ------------------------------------------------------------- moving ---
    Timer {
        id: blinker
        interval: 3200 + Math.random() * 3000
        repeat: true
        running: root.claudeOn && !root.happyEyes && root.mood !== "sleepy"
        onTriggered: interval = 2600 + Math.random() * 3800
    }
    SequentialAnimation {        // thinking: a slow bob
        running: root.claudeOn && root.mood === "thinking"
        loops: Animation.Infinite
        NumberAnimation { target: hopY; property: "y"; to: -root.u * 0.3; duration: 420; easing.type: Easing.InOutSine }
        NumberAnimation { target: hopY; property: "y"; to: 0; duration: 420; easing.type: Easing.InOutSine }
    }
    SequentialAnimation {        // typing: the arms tap, left then right
        running: root.claudeOn && root.mood === "typing"
        loops: Animation.Infinite
        NumberAnimation { target: root; property: "tapL"; to: root.u * 0.55; duration: 90 }
        NumberAnimation { target: root; property: "tapL"; to: 0; duration: 90 }
        NumberAnimation { target: root; property: "tapR"; to: root.u * 0.55; duration: 90 }
        NumberAnimation { target: root; property: "tapR"; to: 0; duration: 90 }
        onRunningChanged: if (!running) { root.tapL = 0; root.tapR = 0 }
    }
    SequentialAnimation {
        id: hopAnim
        NumberAnimation { target: squash; property: "yScale"; to: 0.86; duration: 80; easing.type: Easing.OutQuad }
        ParallelAnimation {
            NumberAnimation { target: squash; property: "yScale"; to: 1.08; duration: 140 }
            NumberAnimation { target: squash; property: "xScale"; to: 0.94; duration: 140 }
            NumberAnimation { target: hopY; property: "y"; to: -root.u * 2.2; duration: 200; easing.type: Easing.OutQuad }
        }
        ParallelAnimation {
            NumberAnimation { target: hopY; property: "y"; to: 0; duration: 210; easing.type: Easing.InQuad }
            NumberAnimation { target: squash; property: "yScale"; to: 1.0; duration: 210 }
            NumberAnimation { target: squash; property: "xScale"; to: 1.0; duration: 210 }
        }
        NumberAnimation { target: squash; property: "yScale"; to: 0.9; duration: 60 }
        NumberAnimation { target: squash; property: "yScale"; to: 1.0; duration: 150; easing.type: Easing.OutBack }
    }
    Timer { id: hop2; interval: 700; onTriggered: hopAnim.restart() }
    SequentialAnimation {
        id: nodAnim
        NumberAnimation { target: hopY; property: "y"; to: root.u * 0.35; duration: 80; easing.type: Easing.OutQuad }
        NumberAnimation { target: hopY; property: "y"; to: 0; duration: 150; easing.type: Easing.OutBack }
    }
    SequentialAnimation {
        id: waveAnim
        NumberAnimation { target: root; property: "waveArm"; to: -root.u * 1.6; duration: 120; easing.type: Easing.OutQuad }
        NumberAnimation { target: root; property: "waveArm"; to: -root.u * 0.6; duration: 140 }
        NumberAnimation { target: root; property: "waveArm"; to: -root.u * 1.6; duration: 140 }
        NumberAnimation { target: root; property: "waveArm"; to: -root.u * 0.6; duration: 140 }
        NumberAnimation { target: root; property: "waveArm"; to: -root.u * 1.6; duration: 140 }
        NumberAnimation { target: root; property: "waveArm"; to: 0; duration: 200; easing.type: Easing.OutBack }
    }
    SequentialAnimation {
        id: shakeAnim
        loops: 2
        NumberAnimation { target: shakeX; property: "x"; to: -root.u * 0.4; duration: 60 }
        NumberAnimation { target: shakeX; property: "x"; to: root.u * 0.4; duration: 90 }
        NumberAnimation { target: shakeX; property: "x"; to: 0; duration: 60 }
    }
    SequentialAnimation {        // note-taker: the pen scribbles a new line
        id: scribbleAnim
        loops: 2
        NumberAnimation { target: root; property: "penX"; to: -root.u * 0.7; duration: 90 }
        NumberAnimation { target: root; property: "penX"; to: root.u * 0.2; duration: 110 }
        NumberAnimation { target: root; property: "penX"; to: 0; duration: 80 }
    }
    SequentialAnimation {
        id: perkAnim
        NumberAnimation { target: hopY; property: "y"; to: -root.u * 0.7; duration: 110; easing.type: Easing.OutQuad }
        NumberAnimation { target: hopY; property: "y"; to: 0; duration: 220; easing.type: Easing.OutBack }
    }
}
