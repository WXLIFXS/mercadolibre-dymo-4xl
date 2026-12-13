import AppKit
import PDFKit
import UniformTypeIdentifiers

final class DropPDF: PDFView {
    var receive: ((URL)->Void)?
    override init(frame:CGRect) { super.init(frame:frame); registerForDraggedTypes([.fileURL]) }
    required init?(coder:NSCoder) { super.init(coder:coder); registerForDraggedTypes([.fileURL]) }
    override func draggingEntered(_ sender:NSDraggingInfo)->NSDragOperation { .copy }
    override func performDragOperation(_ sender:NSDraggingInfo)->Bool {
        guard let url = sender.draggingPasteboard.readObjects(forClasses:[NSURL.self],options:[.urlReadingFileURLsOnly:true])?.first as? URL, url.pathExtension.lowercased()=="pdf" else{return false}
        receive?(url); return true
    }
}
final class Controller: NSObject, NSApplicationDelegate {
    var window:NSWindow!
    let pdf = DropPDF(frame:.zero)
    let info = NSTextField(wrappingLabelWithString: "Selecciona una guía PDF o arrástrala a la vista previa.")
    let status = NSTextField(wrappingLabelWithString:"Impresora: DYMO LabelWriter 4XL · perfil oficial 1744907 · 1 copia")
    let pathLabel = NSTextField(labelWithString:"Sin PDF")
    var selectButton: NSButton!
    var printButton: NSButton!
    var detectButton: NSButton!
    var exactButton: NSButton!
    var topButton: NSButton!
    var manualButton:NSButton!
    let auto = NSButton(checkboxWithTitle:"Imprimir automáticamente al soltar", target:nil, action:nil)
    let fill = NSButton(checkboxWithTitle:"Forzar llenado 4×6",target:nil,action:nil)
    let crops=(0..<4).map{_ in NSTextField(string:"0")}
    let numbers=["Izquierda %","Arriba %","Ancho %","Alto %"]
    var source:URL?
    var prepared:URL?
    var busy=false
    var done=false
    func applicationDidFinishLaunching(_ n: Notification){
        let rect=NSRect(x:0,y:0,width:1000,height:735)
        window=NSWindow(contentRect:rect,styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="MercadoLibre DYMO Seguro 4XL"
        window.minSize=NSSize(width:850,height:610)
        let root=NSView(frame:rect)
        window.contentView=root
        let head=NSTextField(labelWithString:"MercadoLibre → DYMO Seguro 4XL")
        head.font=NSFont.boldSystemFont(ofSize:22)
        let subtitle=NSTextField(wrappingLabelWithString:"El mismo recorte de tu app original, con controles nativos y verificación de una sola etiqueta.")
        subtitle.textColor = .secondaryLabelColor
        selectButton=NSButton(title:"Seleccionar PDF…",target:self,action:#selector(choose))
        selectButton.keyEquivalent="o";selectButton.keyEquivalentModifierMask=[.command]
        printButton=NSButton(title:"Imprimir etiqueta (1 copia)",target:self,action:#selector(printLabel))
        printButton.bezelStyle = .rounded
        printButton.isEnabled=false
        detectButton=NSButton(title:"Detectar guía",target:self,action:#selector(detect))
        exactButton=NSButton(title:"ML exacto A4",target:self,action:#selector(exact))
        topButton=NSButton(title:"Superior completo",target:self,action:#selector(top))
        manualButton=NSButton(title:"Aplicar recorte manual",target:self,action:#selector(manual))
        fill.state = .on
        pdf.autoScales=true;pdf.displayMode = .singlePage;pdf.displaysPageBreaks=false
        pdf.backgroundColor=NSColor(white:0.14,alpha:1)
        pdf.setAccessibilityLabel("Vista previa de etiqueta única")
        pdf.receive = { [weak self] url in self?.load(url, dropped:true) }
        let side=NSStackView();side.orientation = .vertical;side.alignment = .leading;side.distribution = .gravityAreas;side.spacing=12
        let controls:[NSView]=[selectButton,printButton,auto,separator(),detectButton,exactButton,topButton,fill]
        for c in controls { side.addArrangedSubview(c); c.translatesAutoresizingMaskIntoConstraints=false; c.widthAnchor.constraint(lessThanOrEqualToConstant:310).isActive=true }
        for i in 0..<4 {
            let t=NSTextField(labelWithString:numbers[i]);crops[i].setAccessibilityLabel(numbers[i]);crops[i].widthAnchor.constraint(equalToConstant:85).isActive=true
            let row=NSStackView(views:[t,crops[i]]);row.orientation = .horizontal;row.spacing=8;side.addArrangedSubview(row)
        }
        side.addArrangedSubview(manualButton)
        side.addArrangedSubview(separator());side.addArrangedSubview(info);side.addArrangedSubview(status)
        info.maximumNumberOfLines=4;status.maximumNumberOfLines=4
        pathLabel.lineBreakMode = .byTruncatingMiddle
        for v in [head,subtitle,pathLabel,pdf,side]{root.addSubview(v);v.translatesAutoresizingMaskIntoConstraints=false}
        NSLayoutConstraint.activate([
            head.leadingAnchor.constraint(equalTo:root.leadingAnchor,constant:24),head.topAnchor.constraint(equalTo:root.topAnchor,constant:20),
            subtitle.leadingAnchor.constraint(equalTo:head.leadingAnchor),subtitle.topAnchor.constraint(equalTo:head.bottomAnchor,constant:5),subtitle.trailingAnchor.constraint(equalTo:root.trailingAnchor,constant:-24),
            pathLabel.leadingAnchor.constraint(equalTo:head.leadingAnchor),pathLabel.topAnchor.constraint(equalTo:subtitle.bottomAnchor,constant:12),pathLabel.trailingAnchor.constraint(equalTo:root.trailingAnchor,constant:-24),
            pdf.leadingAnchor.constraint(equalTo:head.leadingAnchor),pdf.topAnchor.constraint(equalTo:pathLabel.bottomAnchor,constant:10),pdf.bottomAnchor.constraint(equalTo:root.bottomAnchor,constant:-24),
            side.leadingAnchor.constraint(equalTo:pdf.trailingAnchor,constant:20),side.topAnchor.constraint(equalTo:pdf.topAnchor),side.trailingAnchor.constraint(equalTo:root.trailingAnchor,constant:-24),side.widthAnchor.constraint(equalToConstant:310)
        ])
        window.center();window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
    }
    func separator()->NSBox { let line=NSBox();line.boxType = .separator;return line }
    func setBusy(_ value:Bool) {
        busy=value;selectButton.isEnabled = !value;printButton.isEnabled = !value && prepared != nil && !done
        for b in [detectButton,exactButton,topButton,manualButton] { b?.isEnabled = !value }
    }
    @objc func choose(){
        guard !busy else{return}
        let panel=NSOpenPanel();panel.title="Seleccionar guía PDF de MercadoLibre";panel.allowedContentTypes=[.pdf];panel.allowsMultipleSelection=false
        panel.directoryURL=FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Downloads");panel.canChooseDirectories=false
        panel.beginSheetModal(for:window){[weak self] result in if result == .OK,let u=panel.url { self?.load(u,dropped:false) }}
    }
    func runHelper(_ args:[String], _ callback:@escaping (Result<[String:Any],Error>)->Void) {
        DispatchQueue.global(qos:.userInitiated).async {
            do {
                let p=Process(),out=Pipe()
                p.executableURL=FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/MercadoLibreDymoSeguro/venv/bin/python")
                p.arguments=[Bundle.main.url(forResource:"helper",withExtension:"py")!.path]+args
                p.standardOutput=out;p.standardError=FileHandle.nullDevice
                try p.run();let data=out.fileHandleForReading.readDataToEndOfFile();p.waitUntilExit()
                let parsed=(try JSONSerialization.jsonObject(with:data)) as? [String:Any] ?? [:]
                if p.terminationStatus != 0 {throw NSError(domain:"DYMO Seguro",code:1,userInfo:[NSLocalizedDescriptionKey:parsed["error"] as? String ?? "No se pudo completar la operación"])}
                DispatchQueue.main.async{callback(.success(parsed))}
            } catch { DispatchQueue.main.async{callback(.failure(error))} }
        }
    }
    func load(_ u:URL,dropped:Bool=false,mode:String="auto",override:[Any]?=nil) {
        guard !busy else{return}
        source=u;prepared=nil;done=false;pdf.document=nil;pathLabel.stringValue=u.lastPathComponent
        setBusy(true);info.stringValue="Detectando la guía y comprobando el raster de la DYMO…"
        let tmp=FileManager.default.temporaryDirectory.appendingPathComponent("dymo-seguro-"+UUID().uuidString+".pdf")
        var args=["prepare",u.path,tmp.path,mode]
        if let ov=override,let d=try? JSONSerialization.data(withJSONObject:ov),let s=String(data:d,encoding:.utf8) {args.append(s)}
        runHelper(args){[weak self] result in
          guard let self=self else{return}
          switch result {
          case .success(let data):
            guard let doc=PDFDocument(url:tmp),doc.pageCount==1 else {self.info.stringValue="Error: no se obtuvo exactamente una etiqueta";self.setBusy(false);return}
            self.prepared=tmp;self.pdf.document=doc;self.pdf.autoScales=true
            if let c=data["crop"] as? [Any],c.count==5 {
               for i in 0..<4{if let n=c[i] as? NSNumber {self.crops[i].stringValue=String(format:"%.2f",n.doubleValue)}}
               if let on=c[4] as? Bool{self.fill.state=on ? .on : .off}
            }
            self.info.stringValue="Lista para imprimir. Vista previa de la única etiqueta, comprobada por el filtro real de la DYMO."
            self.setBusy(false);if dropped && self.auto.state == .on { self.printLabel() }
          case .failure(let err):self.info.stringValue=err.localizedDescription;self.setBusy(false)
          }
        }
    }
    @objc func detect(){if let u=source{load(u)}}
    @objc func exact(){if let u=source{load(u,mode:"exact")}}
    @objc func top(){if let u=source{load(u,mode:"top")}}
    @objc func manual(){
        guard let u=source else{return}
        let vals=crops.compactMap{Double($0.stringValue)}
        guard vals.count==4,vals[0]>=0,vals[1]>=0,vals[2]>0,vals[3]>0,vals[0]+vals[2]<=100.01,vals[1]+vals[3]<=100.01 else{info.stringValue="Recorte manual inválido.";return}
        load(u,mode:"manual",override: vals.map{$0 as Any} + [fill.state == .on])
    }
    @objc func printLabel(){
      guard !busy,!done,let u=source,let p=prepared else{return}
      setBusy(true);info.stringValue="Comprobando perfil, duplicados y una sola copia…"
      runHelper(["print",u.path,p.path]){[weak self] result in
        guard let self=self else{return}
        switch result {
        case .success(let data):self.done=true;self.info.stringValue="Una etiqueta enviada. "+(data["result"] as? String ?? "")
        case .failure(let err):self.info.stringValue=err.localizedDescription
        }
        self.setBusy(false)
      }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
}
let app=NSApplication.shared
let d=Controller()
app.setActivationPolicy(.regular)
app.delegate=d
app.run()
