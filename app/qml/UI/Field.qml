import QtQuick
import UI

Item {
    id: root
    property alias text: input.text
    property alias inputItem: input
    property string placeholder: ""
    property int maxLength: 80
    property bool big: false
    signal edited()
    signal accepted()
    implicitHeight: big ? 48 : 40
    implicitWidth: 200

    function focusIt() { input.forceActiveFocus() }

    Rectangle {
        anchors.fill: parent
        radius: Theme.r
        color: Theme.bg
        border.width: input.activeFocus ? 2 : 1
        border.color: input.activeFocus ? Theme.coral : Theme.line
        Behavior on border.color { ColorAnimation { duration: Theme.ms(Theme.fast) } }
    }
    TextInput {
        id: input
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        verticalAlignment: TextInput.AlignVCenter
        color: Theme.ink
        selectionColor: Theme.coralDeep
        selectedTextColor: Theme.ink
        font.family: Theme.body
        font.pixelSize: root.big ? 16 : 14
        maximumLength: root.maxLength
        clip: true
        selectByMouse: true
        activeFocusOnTab: true
        Accessible.name: root.placeholder
        onTextEdited: root.edited()
        onAccepted: root.accepted()
    }
    Txt {
        anchors.left: parent.left
        anchors.leftMargin: 14
        anchors.right: parent.right
        anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        text: root.placeholder
        size: root.big ? 16 : 14
        elide: Text.ElideRight
        color: Theme.ink3
        visible: input.text.length === 0
    }
}
