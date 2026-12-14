import Foundation
import Metal

// Offline, headless Metal render. Output is raw 8-bit RGBA on stdout.
let args = CommandLine.arguments
let device = MTLCreateSystemDefaultDevice()!
let queue = device.makeCommandQueue()!
let scene = args.count>6 ? args[6] : "relay"
let source = try String(contentsOfFile:"film/\(scene).metal", encoding:.utf8)
var art:MTLBuffer? = nil
if scene=="card" {
    let data=try Data(contentsOf:URL(fileURLWithPath:"private/cinema/card.raw"))
    art=data.withUnsafeBytes { device.makeBuffer(bytes:$0.baseAddress!,length:data.count,options:.storageModeShared)! }
}
let library: MTLLibrary
do { library = try device.makeLibrary(source:source,options:nil) }
catch { fputs("\(error)\n",stderr);exit(1) }
func pipeline(_ name:String) -> MTLComputePipelineState {
    try! device.makeComputePipelineState(function:library.makeFunction(name:name)!)
}
let first = pipeline("photograph"), second = pipeline("develop")
let w=Int(args[1])!,h=Int(args[2])!,start=Int(args[3])!,end=Int(args[4])!,samples=Int(args[5])!
let pixels=device.makeBuffer(length:w*h*4,options:.storageModeShared)!
let desc=MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba16Float,width:w,height:h,mipmapped:false)
desc.usage = [.shaderRead,.shaderWrite]
desc.storageMode = .private
let hdr=device.makeTexture(descriptor:desc)!
let tic=Date()
for frame in start..<end {
    autoreleasepool {
        var params=SIMD4<Float>(Float(w),Float(h),Float(frame)/24,Float(samples))
        let b=queue.makeCommandBuffer()!
        for pipe in [first,second] {
            let e=b.makeComputeCommandEncoder()!
            e.setComputePipelineState(pipe)
            e.setBytes(&params,length:16,index:0)
            e.setTexture(hdr,index:0)
            e.setBuffer(pixels,offset:0,index:1)
            if let art=art { e.setBuffer(art,offset:0,index:2) }
            e.dispatchThreads(MTLSize(width:w,height:h,depth:1),threadsPerThreadgroup:MTLSize(width:16,height:8,depth:1))
            e.endEncoding()
        }
        b.commit();b.waitUntilCompleted()
        if let error=b.error { fputs("\(error)\n",stderr);exit(2) }
        fwrite(pixels.contents(),1,w*h*4,stdout)
        if frame%48==0 || frame==end-1 {
            fputs(String(format:"frame %d  %.2f fps\n",frame,Double(frame-start+1)/(-tic.timeIntervalSinceNow)),stderr)
        }
    }
}
