using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
class LayoutCheck {
    [STAThread]
    static void Main() {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        foreach(var english in new [] { false, true }) {
            Files.En=english;
            using(var ui=new Installer(@"C:\Users\Example\AppData\Local\Programs\Flowline\"+Files.Prefix+Guid.NewGuid().ToString("N").Substring(0,12)))
            using(var b=new Bitmap(ui.Width,ui.Height)) {
                ForceHandles(ui);
                ui.DrawToBitmap(b,new Rectangle(0,0,b.Width,b.Height));
#if REMOVE
                string key="Removal-";
#else
                string key="Setup-";
#endif
                b.Save(key+(english?"EN":"ZH")+".png",System.Drawing.Imaging.ImageFormat.Png);
            }
        }
    }
    static void ForceHandles(Control c) {
        var handle=c.Handle;
        foreach(Control cc in c.Controls)ForceHandles(cc);
    }
}
