import AppKit
let base = URL(fileURLWithPath:".local/ComrAde.iconset")
try FileManager.default.createDirectory(at:base,withIntermediateDirectories:true)
for side in [16,32,128,256,512] {
 for scale in [1,2] {
    let n=side*scale
    let bitmap=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:n,pixelsHigh:n,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
    let gc=NSGraphicsContext(bitmapImageRep:bitmap)!
    NSGraphicsContext.current=gc
    let ctx=gc.cgContext
    ctx.scaleBy(x:CGFloat(n)/512,y:CGFloat(n)/512)
    ctx.translateBy(x:256,y:256)
    let box=NSBezierPath(roundedRect:NSRect(x:-230,y:-230,width:460,height:460),xRadius:105,yRadius:105)
    NSColor(calibratedWhite:0.055,alpha:1).setFill()
    box.fill()
    func glow(_ radius:CGFloat){
        let colors=[NSColor.white,NSColor.yellow,NSColor.orange,NSColor.red,NSColor(calibratedRed:0.31,green:0.01,blue:0.01,alpha:1),NSColor.clear]
        let gradient=CGGradient(colorsSpace:CGColorSpaceCreateDeviceRGB(),colors:colors.map{$0.cgColor} as CFArray,locations:[0,0.09,0.18,0.37,0.75,1])!
        ctx.drawRadialGradient(gradient,startCenter:.zero,startRadius:0,endCenter:.zero,endRadius:radius,options:[])
    }
    glow(212)
    for i in 0..<24 {
        let a=CGFloat(i)*CGFloat.pi/12
        for (r,t) in [(188,13),(166,5),(151,3)] {
            ctx.setStrokeColor(r==188 ? NSColor(calibratedWhite:0.54+0.35*cos(a*3),alpha:1).cgColor : NSColor.systemRed.cgColor)
            ctx.setLineWidth(CGFloat(t))
            ctx.addArc(center:.zero,radius:CGFloat(r),startAngle:a,endAngle:a+0.235,clockwise:false)
            ctx.strokePath()
        }
    }
    ctx.setLineWidth(2)
    ctx.setStrokeColor(NSColor(calibratedRed:1,green:0.45,blue:0.2,alpha:0.8).cgColor)
    for _ in 0..<23 {
        ctx.rotate(by:CGFloat.pi/23)
        ctx.strokeEllipse(in:CGRect(x:-128,y:-74,width:256,height:148))
    }
    glow(84)
    let name="icon_\(side)x\(side)"+(scale==2 ? "@2x":"")+".png"
    try bitmap.representation(using:.png,properties:[:])!.write(to:base.appendingPathComponent(name))
 }
}
