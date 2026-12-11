import QtQuick
import UI

Text {
    property int size: 14
    property bool strong: false
    color: Theme.ink
    font.family: Theme.body
    font.pixelSize: size
    font.weight: strong ? Font.DemiBold : Font.Normal
    textFormat: Text.PlainText
}
