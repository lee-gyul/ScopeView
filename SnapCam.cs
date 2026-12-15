using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;
using DirectShowLib;

class SnapCam : ISampleGrabberCB {
    static BinaryWriter output;
    static Stopwatch clock=Stopwatch.StartNew();
    static bool probe;
    static bool halve;
    byte kind;
    byte[] buffer=new byte[640*480*3];
    int count;
    ISampleGrabber grab;
    static void Check(int hr){DsError.ThrowExceptionForHR(hr);}
    public int SampleCB(double time, IMediaSample sample){return 0;}
    public int BufferCB(double time, IntPtr p, int len){
        if(len!=buffer.Length)return 0;
        if(kind==0 && halve && count++%2!=0)return 0;
        if(probe){
            if(kind==1 || count++%300==0) Console.Error.WriteLine("sample {0} at {1}",kind,clock.ElapsedMilliseconds);
            return 0;
        }
        try {
            lock(output){
                Marshal.Copy(p,buffer,0,len);
                output.Write(kind);
                output.Write(clock.Elapsed.Ticks/10);
                output.Write(buffer);
                output.Flush();
            }
        }catch(IOException){Environment.Exit(1);}
        return 0;
    }
    SnapCam(IFilterGraph2 g,ICaptureGraphBuilder2 builder,IBaseFilter source, byte tag){
        kind=tag;
        grab=(ISampleGrabber)new SampleGrabber();
        var mt=new AMMediaType {majorType=MediaType.Video,subType=MediaSubType.RGB24,formatType=FormatType.VideoInfo};
        Check(grab.SetMediaType(mt));
        Check(g.AddFilter((IBaseFilter)grab,"Frames"+tag));
        var sink=(IBaseFilter)new NullRenderer();
        Check(g.AddFilter(sink,"Output"+tag));
        Check(builder.RenderStream(tag==1?PinCategory.Still:PinCategory.Capture,MediaType.Video,source,(IBaseFilter)grab,sink));
        mt=new AMMediaType();
        Check(grab.GetConnectedMediaType(mt));
        var info=(VideoInfoHeader)Marshal.PtrToStructure(mt.formatPtr,typeof(VideoInfoHeader));
        if(info.BmiHeader.Width!=640 || info.BmiHeader.Height!=480)throw new Exception("Unexpected image size");
        DsUtils.FreeAMMediaType(mt);
        Check(grab.SetCallback(this,1));
    }
    [MTAThread]
    static int Main(string[] args){
        try{
            probe=args.Length==0;
            string key=probe?"vid_05e3&pid_f12a":args[0];
            var dev=Array.Find(DsDevice.GetDevicesOfCat(FilterCategory.VideoInputDevice),
                d=>d.DevicePath.IndexOf(key,StringComparison.OrdinalIgnoreCase)>=0);
            Console.Error.WriteLine(dev.DevicePath);
            var g=(IFilterGraph2)new FilterGraph();
            var builder=(ICaptureGraphBuilder2)new CaptureGraphBuilder2();
            Check(builder.SetFiltergraph((IGraphBuilder)g));
            IBaseFilter source;
            Check(g.AddSourceFilterForMoniker(dev.Mon,null,"Microscope",out source));
            if(probe){
                int min,max,step,def;
                VideoProcAmpFlags vf;
                CameraControlFlags cf;
                for(int i=0;i<20;i++){
                    if(source is IAMVideoProcAmp && ((IAMVideoProcAmp)source).GetRange((VideoProcAmpProperty)i,out min,out max,out step,out def,out vf)==0)
                        Console.Error.WriteLine("Amp {0} {1}..{2} {3}",(VideoProcAmpProperty)i,min,max,vf);
                    if(source is IAMCameraControl && ((IAMCameraControl)source).GetRange((CameraControlProperty)i,out min,out max,out step,out def,out cf)==0)
                        Console.Error.WriteLine("Camera {0} {1}..{2} {3}",(CameraControlProperty)i,min,max,cf);
                }
            }
            object obj;
            Check(builder.FindInterface(PinCategory.Capture,MediaType.Video,source,typeof(IAMStreamConfig).GUID,out obj));
            var config=(IAMStreamConfig)obj;
            AMMediaType mt;
            Check(config.GetFormat(out mt));
            int fps=probe?30:int.Parse(args[1]);
            halve=fps==15;
            Marshal.WriteInt64(mt.formatPtr,40,(long)Math.Round(10000000.0/(halve?30:fps)));
            Check(config.SetFormat(mt));
            DsUtils.FreeAMMediaType(mt);
            var video=new SnapCam(g,builder,source,0);
            var still=new SnapCam(g,builder,source,1);
            Check(config.GetFormat(out mt));
            Console.Error.WriteLine("negotiated interval {0}",Marshal.ReadInt64(mt.formatPtr,40));
            DsUtils.FreeAMMediaType(mt);
            IPin pin;
            Check(builder.FindPin(source,PinDirection.Output,PinCategory.Still,MediaType.Video,false,0,out pin));
            var ctrl=(IAMVideoControl)source;
            VideoControlFlags caps;
            ctrl.GetCaps(pin,out caps);
            Console.Error.WriteLine("caps {0}",caps);
            if(!probe)output=new BinaryWriter(Console.OpenStandardOutput());
            Check(((IMediaControl)g).Run());
            Check(ctrl.SetMode(pin,VideoControlFlags.ExternalTriggerEnable));
            if(probe){
                for(int i=0;i<900&&!File.Exists("endstill");i++)System.Threading.Thread.Sleep(200);
            }else Console.ReadLine();
            ((IMediaControl)g).Stop();
            GC.KeepAlive(video); GC.KeepAlive(still);
            return 0;
        }catch(Exception e){Console.Error.WriteLine(e);return 1;}
    }
}
