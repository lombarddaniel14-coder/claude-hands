import QtQuick

// A pixel magnifying glass: a dark rim, a glass you see through, a glint, a wooden handle. Small (7 x 7
// cells, a 3-cell glass) or big (9 x 9 cells, a round 5-cell glass). Whatever is put inside it is clipped
// to the glass, so a character can show her eye enlarged in it; `glass` says where that is.
Item {
    id: root
    property real unit: 4
    property bool big: false
    property color rim: "#2A1F28"
    property color wood: "#8A5A35"
    readonly property int glassCells: big ? 5 : 3
    readonly property alias glass: lens
    default property alias content: lens.data
    width: unit * (big ? 9 : 7)
    height: width

    Item {
        id: lens
        x: root.unit; y: root.unit
        width: root.unit * root.glassCells; height: width
        clip: true
    }
    Rectangle { x: root.unit; y: root.unit; width: lens.width; height: lens.height; color: Qt.rgba(0.72, 0.88, 1.0, root.big ? 0.22 : 0.30) }
    Pixel {      // the glint
        unit: root.unit
        x: root.unit * (root.big ? 2 : 1.25); y: root.unit * (root.big ? 2 : 1.25)
        color: Qt.rgba(1, 1, 1, 0.85)
        rows: root.big ? ["X.", ".."] : ["X"]
        scale: root.big ? 1 : 0.75
        transformOrigin: Item.TopLeft
    }
    Pixel {
        unit: root.unit
        color: root.rim
        rows: root.big ? ["..XXX....", ".X...X...", "X.....X..", "X.....X..", "X.....X..", ".X...X...", "..XXX....", ".........", "........."]
                       : [".XXX...", "X...X..", "X...X..", "X...X..", ".XXX...", ".......", "......."]
    }
    Pixel {
        unit: root.unit
        color: root.wood
        rows: root.big ? [".........", ".........", ".........", ".........", ".........", "......X..", "......XX.", ".......XX", "........X"]
                       : [".......", ".......", ".......", ".......", ".......", "....XX.", ".....XX"]
    }
}
