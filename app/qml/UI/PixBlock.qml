import QtQuick

// One solid block of the pixel creature: coral, with a lighter top edge and a darker bottom edge,
// so he reads as flat 2D pixel art but not a cut-out.
Rectangle {
    property real u: 10
    color: "#EE6D50"
    Rectangle { width: parent.width; height: Math.max(1, parent.u * 0.16); color: "#F6896E" }
    Rectangle { width: parent.width; height: Math.max(1, parent.u * 0.22); y: parent.height - height; color: "#CB553B" }
}
