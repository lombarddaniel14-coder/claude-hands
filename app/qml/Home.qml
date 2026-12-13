import QtQuick
import QtQuick.Window
import UI

// Settings, opened from his right-click menu or the tray menu: is he ready, how to use him, settings,
// and everything he did recently. Closing it just closes it; he stays on screen.
// No `visible` here: main.py decides when it shows (never when started in the tray).
Window {
    id: win
    objectName: "home"
    title: "Claude Hands settings"
    width: 980
    height: 650
    minimumWidth: 820
    minimumHeight: 560
    color: Theme.bg

    property bool quitting: false
    readonly property var st: ctl.status
    readonly property var cfg: ctl.settingsMap
    readonly property var chara: ctl.characterJson ? JSON.parse(ctl.characterJson) : null
    readonly property string talkKey: cfg.talk_key === "rctrl" ? "Right Ctrl" : "Right Alt"

    onClosing: (c) => {
        if (!quitting && !testMode) {
            c.accepted = false
            win.visible = false
        }
    }

    function stateColor(s) { return s === "ready" ? Theme.good : s === "error" ? Theme.bad : s === "off" ? Theme.ink3 : Theme.amber }

    // ------------------------------------------------------------ top bar ---
    Item {
        id: bar
        width: parent.width
        height: 66
        Row {
            anchors.left: parent.left
            anchors.leftMargin: 24
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12
            PixelGuy { visible: !win.chara; unit: 3; anchors.verticalCenter: parent.verticalCenter }
            Image {
                visible: !!win.chara
                source: win.chara && win.chara.icon_png ? win.chara.dir + win.chara.icon : ""
                width: 34; height: 34; smooth: false; mipmap: true
                anchors.verticalCenter: parent.verticalCenter
            }
            Txt { text: "Claude Hands"; size: 22; strong: true; font.family: Theme.display; font.letterSpacing: 0.4; anchors.verticalCenter: parent.verticalCenter }
        }
        Row {
            anchors.right: parent.right
            anchors.rightMargin: 24
            anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            Repeater {
                model: [
                    { "label": "Claude", "state": win.st.claude, "note": win.st.claudeNote },
                    { "label": "Speech", "state": win.st.speech, "note": win.st.speechNote }
                ]
                Rectangle {
                    required property var modelData
                    height: 36
                    width: srow.implicitWidth + 26
                    radius: 18
                    color: Theme.panel2
                    border.width: 1
                    border.color: Theme.line
                    Row {
                        id: srow
                        anchors.centerIn: parent
                        spacing: 9
                        Dot { color: win.stateColor(modelData.state); pulse: win.visible && (modelData.state === "loading" || modelData.state === "warming"); anchors.verticalCenter: parent.verticalCenter }
                        Txt { text: modelData.label; strong: true; size: 13; anchors.verticalCenter: parent.verticalCenter }
                        Txt {
                            text: modelData.state === "ready" ? modelData.note : modelData.state === "loading" || modelData.state === "warming" ? "warming up" : modelData.state === "off" ? "off" : "problem"
                            size: 12; color: Theme.ink3; anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                }
            }
            Rectangle {
                id: pausePill
                objectName: "pausePill"
                height: 36
                width: prow.implicitWidth + 28
                radius: 18
                color: pauseHit.containsMouse ? Theme.raised : Theme.panel2
                border.width: 1
                border.color: win.st.paused ? Theme.line : Qt.rgba(0.91, 0.53, 0.37, 0.45)
                scale: pauseHit.pressed ? 0.97 : 1
                Behavior on scale { NumberAnimation { duration: Theme.ms(Theme.fast) } }
                Row {
                    id: prow
                    anchors.centerIn: parent
                    spacing: 8
                    Txt { text: win.st.paused ? "Paused" : "On"; strong: true; size: 13; anchors.verticalCenter: parent.verticalCenter; color: win.st.paused ? Theme.ink2 : Theme.coral }
                    Txt { text: win.st.paused ? "Turn on" : "Pause"; size: 12; color: Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
                }
                MouseArea { id: pauseHit; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ctl.setSetting("paused", !win.st.paused) }
            }
        }
    }

    // problem banner (sign-in, speech missing)
    Rectangle {
        id: banner
        anchors.top: bar.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        visible: text.length > 0
        height: visible ? bannerText.implicitHeight + 20 : 0
        radius: Theme.r
        color: Qt.rgba(0.95, 0.45, 0.45, 0.1)
        border.width: 1
        border.color: Qt.rgba(0.95, 0.45, 0.45, 0.35)
        readonly property string text: win.st.claude === "error" ? win.st.claudeNote
                                        : win.st.speech === "error" ? win.st.speechNote : ""
        Txt { id: bannerText; anchors.fill: parent; anchors.margins: 10; anchors.leftMargin: 14; text: banner.text; wrapMode: Text.Wrap; size: 13 }
    }

    // ------------------------------------------------------------ body ---
    Item {
        anchors.top: banner.visible ? banner.bottom : bar.bottom
        anchors.topMargin: banner.visible ? 14 : 0
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 24
        anchors.bottomMargin: 22

        // left column
        Scroller {
            id: left
            width: Math.min(450, parent.width * 0.47)
            height: parent.height
            Column {
                width: left.width - 12
                spacing: 16

                Card {
                    width: parent.width
                    height: how.implicitHeight + 36
                    Column {
                        id: how
                        x: 20; y: 18
                        width: parent.width - 40
                        spacing: 14
                        Txt { text: "How to use it"; size: 15; strong: true; font.family: Theme.display; color: Theme.ink2 }
                        Repeater {
                            model: [
                                { "keys": [win.talkKey], "verb": "Hold", "what": "Talk. Let go and it happens." },
                                { "keys": [win.talkKey], "verb": "Tap", "what": "Type a command instead (or click him)." },
                                { "keys": ["Esc"], "verb": "", "what": "Stop what he's doing." }
                            ]
                            Row {
                                required property var modelData
                                spacing: 12
                                Txt { text: modelData.verb; size: 13; color: Theme.ink3; width: 34; anchors.verticalCenter: parent.verticalCenter }
                                Keycap { text: modelData.keys[0]; anchors.verticalCenter: parent.verticalCenter; lit: modelData.verb === "Hold" && ctl.phase === "listening" }
                                Txt { text: modelData.what; size: 14; anchors.verticalCenter: parent.verticalCenter }
                            }
                        }
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        Toggle {
                            objectName: "wakeToggle"
                            width: parent.width
                            checked: !!win.cfg.wake
                            text: "Wake word: say “" + (win.cfg.wake_word || "claude").replace(/^./, c => c.toUpperCase()) + ", …”"
                            note: "For the projector, from across the room. The mic stays on, and what you say is turned into words on this laptop; nothing goes to Claude unless it starts with the wake word."
                            onToggled: (v) => ctl.setSetting("wake", v)
                        }
                        Seg {
                            visible: !!win.cfg.wake
                            width: parent.width
                            options: [{ value: "claude", label: "Claude" }, { value: "buddy", label: "Buddy" }, { value: "computer", label: "Computer" }]
                            value: win.cfg.wake_word || "claude"
                            onPicked: (v) => ctl.setSetting("wake_word", v)
                        }
                    }
                }

                Card {
                    width: parent.width
                    height: tryCol.implicitHeight + 36
                    Column {
                        id: tryCol
                        x: 20; y: 18
                        width: parent.width - 40
                        spacing: 12
                        Txt { text: "Try saying"; size: 15; strong: true; font.family: Theme.display; color: Theme.ink2 }
                        Flow {
                            width: parent.width
                            spacing: 8
                            Repeater {
                                model: ctl.examples
                                Chip { required property var modelData; text: modelData }
                            }
                        }
                    }
                }

                Card {
                    objectName: "memoryCard"
                    width: parent.width
                    height: memCol.implicitHeight + 36
                    Column {
                        id: memCol
                        x: 20; y: 18
                        width: parent.width - 40
                        spacing: 10
                        Txt { text: "Remembered"; size: 15; strong: true; font.family: Theme.display; color: Theme.ink2 }
                        Txt {
                            visible: ctl.memoryList.length === 0
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: "Nothing yet. Say “remember that my gate is B12” and it stays, even after a restart. “What do you remember?” reads it back."
                            size: 13; color: Theme.ink3
                        }
                        Repeater {
                            model: ctl.memoryList
                            Item {
                                required property var modelData
                                width: memCol.width
                                height: Math.max(memText.implicitHeight, forgetBtn.implicitHeight)
                                Txt {
                                    id: memText
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - forgetBtn.width - 10
                                    text: modelData
                                    size: 13
                                    wrapMode: Text.Wrap
                                }
                                Btn {
                                    id: forgetBtn
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    small: true
                                    kind: "quiet"
                                    text: "Forget"
                                    onClicked: ctl.forgetMemory(modelData)
                                }
                            }
                        }
                    }
                }

                Card {
                    width: parent.width
                    height: setCol.implicitHeight + 36
                    Column {
                        id: setCol
                        x: 20; y: 18
                        width: parent.width - 40
                        spacing: 14
                        Txt { text: "Settings"; size: 15; strong: true; font.family: Theme.display; color: Theme.ink2 }
                        Txt { text: "Claude"; size: 12; color: Theme.ink3 }
                        Seg {
                            objectName: "modelSeg"
                            width: parent.width
                            options: [{ value: "smart", label: "Smart (Sonnet)" }, { value: "fast", label: "Fast (Haiku)" }]
                            value: win.cfg.model || "smart"
                            onPicked: (v) => ctl.setSetting("model", v)
                        }
                        Txt { text: "Talk key"; size: 12; color: Theme.ink3 }
                        Seg {
                            objectName: "keySeg"
                            width: parent.width
                            options: [{ value: "ralt", label: "Right Alt" }, { value: "rctrl", label: "Right Ctrl" }]
                            value: win.cfg.talk_key || "ralt"
                            onPicked: (v) => ctl.setSetting("talk_key", v)
                        }
                        Txt {
                            visible: win.cfg.talk_key === "rctrl"
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: "Dictation tools often use Right Ctrl too. If one does, turn one of them off, or both will hear you."
                            size: 12; color: Theme.amber
                        }
                        Txt { visible: ctl.characterList.length > 1; text: "Character"; size: 12; color: Theme.ink3 }
                        Seg {
                            objectName: "charSeg"
                            visible: ctl.characterList.length > 1
                            width: parent.width
                            options: ctl.characterList
                            value: win.cfg.character || ""
                            onPicked: (v) => ctl.setSetting("character", v)
                        }
                        Txt { text: "Size"; size: 12; color: Theme.ink3 }
                        Seg {
                            objectName: "sizeSeg"
                            width: parent.width
                            options: [{ value: "s", label: "Small" }, { value: "m", label: "Medium" }, { value: "l", label: "Large" }]
                            value: win.cfg.buddy_size || "m"
                            onPicked: (v) => ctl.setSetting("buddy_size", v)
                        }
                        Toggle {
                            width: parent.width
                            checked: !!win.cfg.hide_idle
                            text: "Hide him until I talk"
                            note: "Off: he stays on screen (drag him anywhere). On: he pops up when you hold the key or say the wake word."
                            onToggled: (v) => ctl.setSetting("hide_idle", v)
                        }
                        Toggle {
                            width: parent.width
                            checked: win.cfg.spotlight !== false
                            text: "Glow where it acts"
                            note: "Outlines a window it moved and marks a spot it clicked, so the room can follow."
                            onToggled: (v) => ctl.setSetting("spotlight", v)
                        }
                        Toggle {
                            width: parent.width
                            checked: !!win.cfg.start_with_windows
                            text: "Start with Windows"
                            note: "He shows up on screen when Windows starts."
                            onToggled: (v) => ctl.setSetting("start_with_windows", v)
                        }
                    }
                }
            }
        }

        // right column: what it did
        Card {
            anchors.left: left.right
            anchors.leftMargin: 16
            anchors.right: parent.right
            height: parent.height
            Txt { id: recentTitle; x: 20; y: 18; text: "Recent"; size: 15; strong: true; font.family: Theme.display; color: Theme.ink2 }
            Txt {
                anchors.right: parent.right
                anchors.rightMargin: 20
                y: 20
                visible: ctl.history.length > 0
                text: "Instant = done on this laptop · Claude = asked Claude"
                size: 11
                color: Theme.ink3
            }
            Item {
                anchors.fill: parent
                anchors.topMargin: 50
                visible: ctl.history.length === 0
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 80
                    spacing: 10
                    PixelGuy { anchors.horizontalCenter: parent.horizontalCenter; unit: 5 }
                    Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: "Nothing yet."; size: 16; strong: true }
                    Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: "Hold " + win.talkKey + " and say “open Notepad and write a hello to Sam”."; size: 14; color: Theme.ink2 }
                }
            }
            ListView {
                id: list
                objectName: "historyList"
                anchors.fill: parent
                anchors.topMargin: 50
                anchors.bottomMargin: 10
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                clip: true
                model: ctl.history
                spacing: 2
                boundsBehavior: Flickable.StopAtBounds
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    width: list.width
                    height: rowCol.implicitHeight + 20
                    radius: Theme.r
                    color: rowHit.containsMouse ? Theme.panel2 : "transparent"
                    MouseArea { id: rowHit; anchors.fill: parent; hoverEnabled: true }
                    Column {
                        id: rowCol
                        x: 12; y: 10
                        width: parent.width - 24 - meta.width - 10
                        spacing: 4
                        Txt { width: parent.width; text: modelData.text; size: 14; strong: true; elide: Text.ElideRight
                              color: modelData.cancelled ? Theme.ink3 : Theme.ink }
                        Txt {
                            width: parent.width
                            text: modelData.cancelled ? "Stopped"
                                : modelData.error ? modelData.error
                                : modelData.said ? "“" + modelData.said + "”"
                                : (modelData.steps || []).join("  ·  ")
                            size: 12
                            color: modelData.error ? Theme.bad : Theme.ink3
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                        }
                    }
                    Column {
                        id: meta
                        anchors.right: parent.right
                        anchors.rightMargin: 12
                        y: 10
                        spacing: 4
                        Chip {
                            anchors.right: parent.right
                            filled: true
                            text: modelData.route === "instant" ? "Instant" : "Claude"
                            tint: modelData.route === "instant" ? Theme.good : Theme.coral
                        }
                        Txt {
                            anchors.right: parent.right
                            text: (modelData.at || "").slice(11, 16) + (modelData.first_s !== undefined && !modelData.cancelled ? "  ·  " + Number(modelData.first_s).toFixed(1) + " s" : "")
                            size: 11
                            color: Theme.ink3
                        }
                    }
                }
            }
        }
    }
}
