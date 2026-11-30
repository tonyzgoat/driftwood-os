/* Driftwood installer slideshow (shown while files are copied).
 * GPL-3.0-or-later, Driftwood OS project. */
import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation {
    id: presentation

    function nextSlide() { presentation.goToNextSlide(); }
    Timer { id: advance; interval: 9000; running: presentation.activatedInCalamares; repeat: true; onTriggered: nextSlide() }

    function onActivate() { presentation.currentSlide = 0; }
    function onLeave() { }

    component DwSlide: Slide {
        property string heading: ""
        property string body: ""
        Rectangle { anchors.fill: parent; color: "#F4EFE8" }
        Image { source: "logo.png"; width: 72; height: 72; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.12; fillMode: Image.PreserveAspectFit }
        Text {
            text: heading; color: "#2B2A28"; font.pixelSize: 26; font.weight: Font.DemiBold
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.12 + 92
        }
        Text {
            text: body; color: "#5A554E"; font.pixelSize: 15; wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter; width: parent.width * 0.7
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.12 + 140
        }
    }

    DwSlide { heading: "Welcome to Driftwood"; body: "A calm, light desktop that makes older PCs feel quick again." }
    DwSlide { heading: "Find anything"; body: "Press Super+Space to open apps, find files, do sums or jump to a setting." }
    DwSlide { heading: "Windows programs"; body: "Double-click a .exe or .msi. Driftwood runs it with Wine in its own bottle. Many programs work, not all: see the compatibility list in System Settings." }
    DwSlide { heading: "More apps"; body: "The App Store has thousands of free apps from Debian and Flathub. LibreOffice and Thunderbird are one click away in Settings > Optional Apps." }
    DwSlide { heading: "Make it yours"; body: "Light or dark, seven accent colours, and a Reduce Effects switch for the oldest machines." }
}
