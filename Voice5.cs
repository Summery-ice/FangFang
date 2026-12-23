using System;
using System.IO;
using System.Text;
using Windows.Media.SpeechSynthesis;
using Windows.Media.SpeechRecognition;
using Windows.Globalization;
using System.Runtime.InteropServices.WindowsRuntime;
class Voice {
 static T Wait<T>(object op) {
  foreach(var m in typeof(System.WindowsRuntimeSystemExtensions).GetMethods())
   if(m.Name=="AsTask" && m.IsGenericMethodDefinition && m.GetGenericArguments().Length==1 && m.GetParameters().Length==1 && m.GetParameters()[0].ParameterType.Name=="IAsyncOperation`1")
    return ((System.Threading.Tasks.Task<T>)m.MakeGenericMethod(typeof(T)).Invoke(null,new[]{op})).GetAwaiter().GetResult();
  throw new Exception("No WinRT task");
 }
 static int Main(string[] args) {
  try {
   if (args[0]=="say") {
    string text=Encoding.UTF8.GetString(Convert.FromBase64String(Console.ReadLine()));
    using(var s=new SpeechSynthesizer()) {
     foreach(var voice in SpeechSynthesizer.AllVoices)
      if(voice.DisplayName.EndsWith(args[1],StringComparison.OrdinalIgnoreCase)) s.Voice=voice;
     if(!s.Voice.Language.StartsWith("zh")) throw new Exception("No Chinese voice");
     using(var audio=Wait<SpeechSynthesisStream>(s.SynthesizeTextToStreamAsync(text)))
     using(var src=(Stream)Array.Find(typeof(WindowsRuntimeStreamExtensions).GetMethods(), m=>m.Name=="AsStreamForRead" && m.GetParameters().Length==1).Invoke(null,new object[]{audio})) using(var data=new MemoryStream()){
      src.CopyTo(data);
      Console.WriteLine(Convert.ToBase64String(data.ToArray()));
     }
    }
    return 0;
   }
   using(var r=new SpeechRecognizer(new Language("zh-Hans-CN"))) {
    var words=new[]{"糯铃","小糯铃","糯铃你好","跳一下","去散步","追毛线球","跳到窗沿","回到任务栏","洗洗脸","伸懒腰","晚安","安静","早上好","陪陪我","我好累","我好开心","好可爱"};
    r.Constraints.Add(new SpeechRecognitionListConstraint(words,"local"));
    var status=Wait<SpeechRecognitionCompilationResult>(r.CompileConstraintsAsync()).Status;
    if(status!=SpeechRecognitionResultStatus.Success) throw new Exception(status.ToString());
    if(args[0]=="check") {Console.WriteLine("OK");return 0;}
    if(args[0]!="listen") return 2;
    r.Timeouts.InitialSilenceTimeout=TimeSpan.FromSeconds(7);
    var res=Wait<SpeechRecognitionResult>(r.RecognizeAsync());
    if(res.Status==SpeechRecognitionResultStatus.Success && (res.Confidence==SpeechRecognitionConfidence.High || res.Confidence==SpeechRecognitionConfidence.Medium))
     Console.WriteLine(Convert.ToBase64String(Encoding.UTF8.GetBytes(res.Text)));
    else Console.WriteLine("NONE");
   }
   return 0;
  } catch(Exception ex) {Console.Error.WriteLine(ex.GetType().Name+" "+ex.Message);return 1;}
 }
}

