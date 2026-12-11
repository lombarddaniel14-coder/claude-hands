import QtQuick
import UI

// The pixel creature, still: for headers and icons where he should not move.
Item {
    id: root
    property real unit: 3
    width: unit * 12
    height: unit * 8
    Pixel {
        unit: root.unit
        color: "#EE6D50"
        rows: ["..XXXXXXXX..", "..XXXXXXXX..", "XXXXXXXXXXXX", "XXXXXXXXXXXX", "..XXXXXXXX..", "..XXXXXXXX..", "..X.X..X.X..", "..X.X..X.X.."]
    }
    Pixel {
        unit: root.unit
        color: "#17120F"
        rows: ["............", "...X....X...", "............", "............", "............", "............", "............", "............"]
    }
}
