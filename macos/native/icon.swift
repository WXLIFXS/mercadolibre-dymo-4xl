import AppKit
let size=CGSize(width:1024,height:1024)
let rep=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:1024,pixelsHigh:1024,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=NSGraphicsContext(bitmapImageRep:rep)
func round(_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat,_ r:CGFloat,_ c:NSColor){
  c.setFill();NSBezierPath(roundedRect:CGRect(x:x,y:y,width:w,height:h),xRadius:r,yRadius:r).fill()
}
func color(_ r:CGFloat,_ g:CGFloat,_ b:CGFloat)->NSColor{NSColor(red:r,green:g,blue:b,alpha:1)}
let bg=NSBezierPath(roundedRect:CGRect(x:82,y:82,width:860,height:860),xRadius:190,yRadius:190)
NSColor.black.withAlphaComponent(0.13).setFill();NSBezierPath(roundedRect:CGRect(x:82,y:64,width:860,height:860),xRadius:190,yRadius:190).fill()
NSGradient(starting:color(0.10,0.64,0.58),ending:color(0.025,0.25,0.30))!.draw(in:bg,angle:90)
round(211,270,602,438,105,color(0.055,0.12,0.16))
round(211,300,602,440,105,color(0.83,0.89,0.92))
round(238,468,548,247,76,color(0.95,0.97,0.98))
round(272,484,480,66,23,color(0.07,0.14,0.18))
round(327,254,370,294,27,color(0.91,0.93,0.94))
round(337,276,350,266,22,color(1,1,1))
var x:CGFloat=373
for (i,w) in [16,8,23,12,8,18,9,28,13,7,19,10,18,7,24,12].enumerated(){
 let width=CGFloat(w);round(x,344,width,130,1,color(0.055,0.12,0.16));x += width + CGFloat(i%3==0 ? 8:6)
 if x > 655 {break}
}
round(383,309,237,13,6,color(0.54,0.63,0.65))
round(663,641,62,20,10,color(0.10,0.66,0.52))
round(664,595,61,19,9,color(0.65,0.75,0.77))
NSGraphicsContext.restoreGraphicsState()
try rep.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:"icon1024.png"))
