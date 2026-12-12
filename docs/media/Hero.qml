import QtQuick
import QtQuick.Window
import UI

// The README's hero GIF: him cycling through his moods, with a label. make_media.py moves `t` along.
Window {
    id: win
    width: 440
    height: 300
    color: "#0D1117"
    property real t: 0
    readonly property var beats: [
        [0.0, "idle", "hanging out"], [1.4, "listening", "listening to you"], [3.2, "thinking", "thinking"],
        [4.6, "typing", "typing for you"], [6.2, "happy", "done!"], [7.4, "love", "thanks? aw"],
        [8.6, "notes", "taking notes for you"], [10.8, "sleepy", "napping after 10 quiet minutes"],
        [12.6, "idle", "hanging out"]]
    readonly property var beat: {
        let b = beats[0]
        for (let i = 0; i < beats.length; i++) if (t >= beats[i][0]) b = beats[i]
        return b
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#161B22" }
            GradientStop { position: 1; color: "#0D1117" }
        }
    }
    Mascot {
        id: guy
        s: 120
        anchors.horizontalCenter: parent.horizontalCenter
        y: 8
        mood: win.beat[1]
        level: win.beat[1] === "listening" ? 0.3 + 0.45 * Math.abs(Math.sin(win.t * 8)) : 0
        talking: false
    }
    onBeatChanged: {
        const m = beat[1]
        if (m === "listening") guy.react("perk")
        if (m === "happy") { guy.react("hop"); guy.emote = ""; guy.emote = "sparkle" }
        if (m === "love") { guy.emote = ""; guy.emote = "heart" }
        if (m === "idle" && t > 1) guy.react("wave")
        if (m === "notes") { guy.paperLines = 1; scribbler.start() }
    }
    Timer { id: scribbler; interval: 520; repeat: true; running: false
            onTriggered: { if (win.beat[1] !== "notes") { stop(); return } guy.react("scribble") } }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height - 46
        text: win.beat[2]
        color: "#C9D1D9"
        font.family: "Segoe UI"
        font.pixelSize: 18
        font.weight: Font.DemiBold
    }
}
