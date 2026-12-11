import QtQuick

// A tiny pixel sprite drawn from rows of text: "X" is a filled pixel, anything else is empty.
Item {
    id: root
    property var rows: []
    property real unit: 4
    property color color: "white"
    readonly property int cols: rows.length ? rows[0].length : 0
    width: cols * unit
    height: rows.length * unit
    Repeater {
        model: {
            const out = []
            for (let r = 0; r < root.rows.length; r++)
                for (let c = 0; c < root.rows[r].length; c++)
                    if (root.rows[r][c] === "X") out.push([c, r])
            return out
        }
        Rectangle {
            required property var modelData
            x: modelData[0] * root.unit
            y: modelData[1] * root.unit
            width: root.unit + 0.5        // a hair of overlap: no seams between pixels
            height: root.unit + 0.5
            color: root.color
        }
    }
}
