import AppKit

// Renders a 1024×1024 app icon: a soft rounded-square with a white speech bubble
// containing "あ" and "A" — a quiet Japanese⇄English translation motif.
//
// Compile: swiftc packaging/macos/make-icon.swift -framework AppKit -o /tmp/makeicon
// Run:     /tmp/makeicon [outPath topHex bottomHex inkHex]
// Defaults to packaging/macos/AppIcon.png with the shipped palette.

func color(_ hex: String) -> NSColor {
    var v: UInt64 = 0
    Scanner(string: hex.replacingOccurrences(of: "#", with: "")).scanHexInt64(&v)
    return NSColor(
        srgbRed: CGFloat((v >> 16) & 0xFF) / 255,
        green: CGFloat((v >> 8) & 0xFF) / 255,
        blue: CGFloat(v & 0xFF) / 255,
        alpha: 1
    )
}

let args = CommandLine.arguments
let outPath = args.count > 1 ? args[1] : "packaging/macos/AppIcon.png"
let topColor = color(args.count > 4 ? args[2] : "34D0C0")
let bottomColor = color(args.count > 4 ? args[3] : "12A594")
let inkColor = args.count > 4 ? color(args[4]) : color("0C5F57")

let size: CGFloat = 1024
guard
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: Int(size), pixelsHigh: Int(size),
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
    ),
    let ctx = NSGraphicsContext(bitmapImageRep: rep)
else { fatalError("could not create bitmap context") }

NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = ctx
let cg = ctx.cgContext
let full = CGRect(x: 0, y: 0, width: size, height: size)

// Background: rounded square with a soft vertical indigo gradient.
let corner = size * 0.2237
let bg = CGPath(roundedRect: full, cornerWidth: corner, cornerHeight: corner, transform: nil)
cg.saveGState()
cg.addPath(bg)
cg.clip()
let gradient = CGGradient(
    colorsSpace: CGColorSpaceCreateDeviceRGB(),
    colors: [topColor.cgColor, bottomColor.cgColor] as CFArray, locations: [0, 1]
)!
cg.drawLinearGradient(gradient, start: CGPoint(x: 0, y: size), end: CGPoint(x: 0, y: 0), options: [])
cg.restoreGState()

// Speech bubble: white rounded rect with a small tail, softly shadowed.
let bubble = CGRect(x: size * 0.185, y: size * 0.30, width: size * 0.63, height: size * 0.44)
let bubbleRadius = bubble.height * 0.30
let bubblePath = CGMutablePath()
bubblePath.addRoundedRect(in: bubble, cornerWidth: bubbleRadius, cornerHeight: bubbleRadius)
// Tail pointing down-left.
let tailX = bubble.minX + bubble.width * 0.24
bubblePath.move(to: CGPoint(x: tailX, y: bubble.minY + 8))
bubblePath.addLine(to: CGPoint(x: tailX - size * 0.055, y: bubble.minY - size * 0.085))
bubblePath.addLine(to: CGPoint(x: tailX + size * 0.10, y: bubble.minY + 8))
bubblePath.closeSubpath()

cg.saveGState()
cg.setShadow(offset: CGSize(width: 0, height: -size * 0.012), blur: size * 0.03,
             color: NSColor(white: 0, alpha: 0.18).cgColor)
cg.addPath(bubblePath)
cg.setFillColor(NSColor.white.cgColor)
cg.fillPath()
cg.restoreGState()

// "あ / A": Japanese and Latin glyphs, a translation motif.
let ink = inkColor
func draw(_ s: String, font: NSFont, centerX: CGFloat, centerY: CGFloat, color: NSColor = ink) {
    let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: color]
    let str = NSAttributedString(string: s, attributes: attrs)
    let sz = str.size()
    str.draw(at: CGPoint(x: centerX - sz.width / 2, y: centerY - sz.height / 2))
}
let midY = bubble.midY
draw("あ", font: .systemFont(ofSize: size * 0.24, weight: .bold),
     centerX: bubble.minX + bubble.width * 0.30, centerY: midY)
draw("/", font: .systemFont(ofSize: size * 0.20, weight: .light),
     centerX: bubble.midX, centerY: midY, color: ink.withAlphaComponent(0.45))
draw("A", font: .systemFont(ofSize: size * 0.24, weight: .heavy),
     centerX: bubble.minX + bubble.width * 0.71, centerY: midY)

NSGraphicsContext.restoreGraphicsState()

let outURL = URL(fileURLWithPath: outPath)
guard let png = rep.representation(using: .png, properties: [:]) else {
    fatalError("could not encode PNG")
}
try! png.write(to: outURL)
print("wrote \(outURL.path)")
