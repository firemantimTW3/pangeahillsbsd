// PangeaHillsBSD's panel: the menu, pinned programs, vitals and updates, and KDE's own tray and clock.
var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.ceil(gridUnit * 2.5 / 2)

var menu = panel.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "pangeahillsbsd")

var tasks = panel.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
// a pin whose program is not installed would be a blank square
tasks.writeConfig("launchers", [
    "firefox.desktop", "google-chrome.desktop", "libreoffice-startcenter.desktop", "org.kde.dolphin.desktop",
    "org.kde.konsole.desktop", "systemsettings.desktop"].filter(function (name) {
        return applicationExists(name)
    }).map(function (name) {
        return "applications:" + name
    }).join(","))

panel.addWidget("org.kde.plasma.marginsseparator")
panel.addWidget("org.pangeahillsbsd.vitals")
panel.addWidget("org.pangeahillsbsd.update")
panel.addWidget("org.kde.plasma.systemtray")
panel.addWidget("org.kde.plasma.digitalclock")
panel.addWidget("org.kde.plasma.showdesktop")

var all = desktopsForActivity(currentActivity())
for (var i = 0; i < all.length; i++) {
    all[i].wallpaperPlugin = "org.kde.image"
    all[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"]
    all[i].writeConfig("Image", "file:///usr/local/share/wallpapers/PangeaHillsBSD/")
}
