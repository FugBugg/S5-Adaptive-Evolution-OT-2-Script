using System.Globalization;
using System.Text.Json.Nodes;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Text;
using Windows.Storage.Pickers;
using WinRT.Interop;

namespace Group6;
public sealed partial class MainWindow : Window
{
    private JsonObject config = new();
    private JsonObject? report;
    private readonly List<Action> edits = [];
    private readonly Dictionary<int, Button> nav = new();
    private int current=0;
    private JsonObject? importedWorkbook;
    private int importedPlate=0;
    private bool pendingImport;
    private readonly HashSet<string> pendingWells = new();
    private int topCount=3;
    private bool ready, busy;
    private static readonly string[] Sections = ["Source & allocation", "Stocks & targets", "Hardware", "Summary", "Export"];
    private static readonly string[] Subs = ["SUBSTRATE_1", "SUBSTRATE_2", "SUBSTRATE_3"];
    private static readonly string[] Conditions = ["increment_1_concentrations", "increment_2_concentrations", "SUBSTRATE_1_ONLY_concentrations"];
    private static readonly string[] ConditionLabels = ["Plate 1 · increment 1", "Plate 2 · increment 2", "Positive controls · substrate 1 only"];
    private static readonly string[] SlotKeys = ["SOURCE_PLATE_SLOT", "STEP_1_DESTINATION_PLATE_SLOT", "STEP_2_DESTINATION_PLATE_SLOT", "MEDIA_RESERVOIR_SLOT", "COMBINED_RESERVOIR_SLOT", "MULTI_TIP_SLOT", "MULTI_TIP_SLOT_2", "MULTI_TIP_SLOT_3", "SINGLE_TIP_SLOT", "NORMALIZATION_PLATE_SLOT"];
    private static readonly string[] SlotNames = ["Source plate", "Step 1 plate", "Step 2 plate", "Stock reservoir", "Combined reservoir", "Multi tips 1", "Multi tips 2", "Multi tips 3", "Single tips", "Normalization plate"];
    private static readonly string[] ParentColors = ["D5E8F8", "D9EFDF", "FCE4CB", "E9DDF5", "FAE0E6", "D3EEEE", "E7E9BD", "F5D5C8", "D9DDF9"];
    private static SolidColorBrush Brush(string hex) => new(Windows.UI.Color.FromArgb(255, Convert.ToByte(hex[..2],16),Convert.ToByte(hex.Substring(2,2),16),Convert.ToByte(hex.Substring(4,2),16)));
    private static TextBlock Text(string text, double size=15, string color="153344", bool bold=false) => new() { Text=text, FontSize=size, Foreground=Brush(color), TextWrapping=TextWrapping.Wrap, FontWeight=bold?FontWeights.SemiBold:FontWeights.Normal };
    private static StackPanel Stack(double spacing=10) => new(){Spacing=spacing};
    private static Border Card(UIElement child) => new(){Child=child, Padding=new Thickness(18), Background=Brush("FFFFFF"), BorderBrush=Brush("DCE5EC"), BorderThickness=new Thickness(1), CornerRadius=new CornerRadius(10)};
    private static string S(JsonNode? node) => node is JsonValue v && v.TryGetValue<string>(out var s)?s:node?.ToJsonString()??"";
    private static string F(JsonNode? node) => double.TryParse(S(node),NumberStyles.Float,CultureInfo.InvariantCulture,out var v)?v.ToString("0.##",CultureInfo.InvariantCulture):S(node);
    private static JsonObject Obj(JsonNode? n) => n!.AsObject();
    private JsonArray Parents => config["parent_layout"]!.AsArray();
    private static Grid GridOf(int cols) { var g=new Grid{ColumnSpacing=10,RowSpacing=7};for(int i=0;i<cols;i++)g.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1,GridUnitType.Star)});return g; }
    private static void Place(Grid g, FrameworkElement e, int col, int row=0){while(g.RowDefinitions.Count<=row)g.RowDefinitions.Add(new RowDefinition{Height=GridLength.Auto});Grid.SetColumn(e,col);Grid.SetRow(e,row);g.Children.Add(e);}
    private static ScrollViewer Wide(FrameworkElement child,double minWidth=0){child.MinWidth=minWidth;return new(){Content=child,HorizontalScrollBarVisibility=ScrollBarVisibility.Auto,HorizontalScrollMode=ScrollMode.Enabled,VerticalScrollBarVisibility=ScrollBarVisibility.Disabled,VerticalScrollMode=ScrollMode.Disabled,ZoomMode=ZoomMode.Disabled};}
    private static Button ActionButton(string label,Func<Task> action){var b=new Button{Content=label,MinHeight=36};b.Click+=async(_,_)=>await action();return b;}

    public MainWindow(){
        InitializeComponent();
        Sidebar.Children.Add(Text("WORKSPACE",13,"536B7A",true));
        for(int i=0;i<Sections.Length;i++){int j=i;var b=ActionButton($"{i+1:00}  {Sections[i]}",()=>Navigate(j));b.HorizontalAlignment=HorizontalAlignment.Stretch;b.HorizontalContentAlignment=HorizontalAlignment.Left;Sidebar.Children.Add(b);nav[i]=b;}
        Sidebar.Children.Add(Card(Text("Annotated-code edition\nAnnotated_code(1).py\nOT-2 · API 2.26\nNative Windows interface",13,"486170")));
        Root.SizeChanged+=(_,e)=>{bool compact=e.NewSize.Width<900;NavColumn.Width=new GridLength(compact?185:240);Page.Margin=compact?new Thickness(14):new Thickness(30,26,30,32);HeaderDetails.Visibility=compact?Visibility.Collapsed:Visibility.Visible;};
        Root.Loaded+=async(_,_)=>{if(!ready&&!busy)await Guard(async()=>{var data=await EngineClient.Call(new JsonObject{{"action","defaults"}});Apply(data);ready=true;Render();SetStatus("Select wells on the prepared source plate; Excel import is optional");});};
        UpdateButtons();
    }
    private void Apply(JsonObject data){config=Obj(data["config"].DeepClone());report=Obj(data["report"].DeepClone());}
    private void SetStatus(string message,bool error=false){Status.Text=message;Status.Foreground=Brush(error?"A33131":"486170");StatusDot.Fill=Brush(error?"C44D4D":"1E8A5A");}
    private async Task Guard(Func<Task> action){if(busy)return;busy=true;BusyRing.IsActive=true;BusyRing.Visibility=Visibility.Visible;UpdateButtons();try{await action();}catch(Exception ex){StartupLog.Write(ex.ToString());SetStatus(ex.Message,true);}finally{busy=false;BusyRing.IsActive=false;BusyRing.Visibility=Visibility.Collapsed;UpdateButtons();}}
    private void UpdateButtons(){BackButton.IsEnabled=ready&&!busy&&current>0;NextButton.IsEnabled=ready&&!busy;NextButton.Content=current==4?"Refresh checks":"Save & continue";foreach(var b in nav.Values)b.IsEnabled=ready&&!busy;}
    private void Commit(){foreach(var a in edits)a();}
    private async Task Preview(){var r=await EngineClient.Call(new JsonObject{{"action","preview"},{"config",config.DeepClone()}});Apply(r);}
    private List<string> StageIssues(int step){
        if(report==null)return [];
        if(step>=2)return report["errors"]!.AsArray().Select(S).ToList();
        var stages=report["stage_errors"]!.AsArray();
        return stages.Take(step+1).SelectMany(x=>x!.AsArray().Select(S)).ToList();
    }
    private async Task Navigate(int i)=>await Guard(async()=>{
        if(!ready)return;int target=Math.Clamp(i,0,4);
        if(current==0 && target>0 && pendingImport){SetStatus("Apply the imported well selection or switch to manual selection before continuing.",true);return;}
        Commit();await Preview();
        if(target>current){
            for(int stage=0;stage<Math.Min(target,3);stage++){
                if(StageIssues(stage).Count==0)continue;
                current=stage;Render();SetStatus($"Resolve the {StageIssues(stage).Count} blocking issue(s) in {Sections[stage]} before continuing.",true);return;
            }
        }
        current=target;Render();var count=StageIssues(Math.Min(current,2)).Count;SetStatus($"{Sections[current]} · {count} blocking issue(s)",count>0);
    });
    private async void Back_Click(object sender,RoutedEventArgs e)=>await Navigate(current-1);
    private async void Next_Click(object sender,RoutedEventArgs e)=>await Navigate(Math.Min(current+1,4));
    private void Header(string title,string subtitle){Page.Children.Add(Text(title,27,"15232E",true));Page.Children.Add(Text(subtitle,14,"536B7A"));}
    private StackPanel Field(JsonObject target,string key,string label,string kind="number",bool locked=false){
        var s=Stack(4);s.Children.Add(Text(label,13,"486170",true));var t=new TextBox{Text=S(target[key]),IsReadOnly=locked,HorizontalAlignment=HorizontalAlignment.Stretch};s.Children.Add(t);
        if(!locked)edits.Add(()=>{string value=t.Text.Trim();if(kind=="text"){target[key]=value;return;}if(kind=="int"){if(!int.TryParse(value,NumberStyles.Integer,CultureInfo.InvariantCulture,out int j))throw new ArgumentException(label+" must be an integer.");target[key]=j;return;}if(!double.TryParse(value,NumberStyles.Float,CultureInfo.InvariantCulture,out double n)||!double.IsFinite(n))throw new ArgumentException(label+" must be a finite number.");target[key]=n;});return s;
    }
    private void Fields(StackPanel panel,JsonObject obj,params (string key,string label,string kind)[] fields){var g=GridOf(2);for(int i=0;i<fields.Length;i++){var f=fields[i];Place(g,Field(obj,f.key,f.label,f.kind),i%2,i/2);}panel.Children.Add(g);}
    private void Section(string title,StackPanel s){var card=Stack();card.Children.Add(Text(title,18,"153344",true));card.Children.Add(s);Page.Children.Add(Card(card));}
    private void Render(){
        edits.Clear();Page.Children.Clear();StepperHost.Children.Clear();
        for(int i=0;i<Sections.Length;i++){int j=i;var b=ActionButton($"{i+1}  {Sections[i]}",()=>Navigate(j));b.Margin=new Thickness(4,0,4,0);if(i==current){b.Background=Brush("0C6B74");b.Foreground=Brush("FFFFFF");}StepperHost.Children.Add(b);nav[i].Background=Brush(i==current?"CDE3E7":"EEF3F7");}
        StepCaption.Text=$"Step {current+1} of 5";
        switch(current){case 0:RenderParents();break;case 1:RenderStocks();break;case 2:RenderHardware();break;case 3:RenderSummary();break;case 4:RenderExport();break;}
        UpdateButtons();
    }
    private void Recolumn(List<int> counts){int next=1;for(int i=0;i<Parents.Count;i++){var p=Obj(Parents[i]);var a=new JsonArray();for(int j=0;j<counts[i];j++)a.Add(next++);p["parent"]=i+1;p["columns"]=a;}}
    private List<int> Counts()=>Parents.Select(p=>p!["columns"]!.AsArray().Count).ToList();
    private async Task ChangeParents(Action action)=>await Guard(async()=>{Commit();action();await Preview();Render();});
    private int ParentMaximum(int i){return report?["normalization"] is JsonArray norm && i<norm.Count ? norm[i]!["possible_columns"]!.GetValue<int>():0;}
    private int AvailableColumns()=>12-(int)Math.Ceiling((Parents.Count+1)/4.0);
    private void SelectManualWell(string well){
        var existing=Parents.Select((p,i)=>(p,i)).FirstOrDefault(t=>S(t.p!["source_well"])==well);
        var counts=Counts();
        if(existing.p!=null){if(Parents.Count==1)throw new ArgumentException("At least one parent must remain selected.");Parents.RemoveAt(existing.i);counts.RemoveAt(existing.i);}
        else{if(Parents.Count>=9)throw new ArgumentException("At most nine parents can be selected.");Parents.Add(new JsonObject{{"parent",Parents.Count+1},{"source_well",well},{"od600",1.0},{"columns",new JsonArray()}});counts.Add(1);}
        Recolumn(counts);config["source_mode"]="manual";config["source_plate"]="Prepared source plate";
    }
    private async Task ChangeAllocation(int index,int delta)=>await Guard(async()=>{
        Commit();await Preview();var counts=Counts();int next=counts[index]+delta;
        if(next<1)throw new ArgumentException("Remove the selected parent instead of allocating zero columns.");
        if(delta>0&&(next>ParentMaximum(index)||counts.Sum()+delta>AvailableColumns()))throw new ArgumentException("Allocation exceeds the parent-volume or plate-column limit. Recalculate after editing inputs.");
        counts[index]=next;Recolumn(counts);await Preview();Render();SetStatus("Allocation updated");
    });
    private void RenderParents(){
        Header("Source plate & column allocation","Select source wells manually or import an OD600 Excel workbook. Choose 1–9 wells from one physical plate, then allocate destination columns. All selected wells use the shared source volume.");
        var s=Stack();Fields(s,config,("experiment_label","Experiment label","text"),("target_od600","Target OD600","number"),("destination_volume_ul","Final volume (µL; fixed at 100)","number"),("source_volume_ul","Source volume per well (µL)","number"),("SAFETY_MEDIA","Media safety factor","number"),("SAFETY_CELLS","Cell safety factor","number"));s.Children.Add(Text("Cell safety factor: extra normalized suspension to cover transfer losses (1.2 = 20% extra). Media safety factor: excess condition medium for preparation and dispensing (2 = twice the required amount). Positive-control media uses a fixed factor of 3 in the protocol.",13,"687D8B"));s.Children.Add(Text($"Fixed per well: {F(config["media_volume_per_destination_well_ul"])} µL medium + {F(config["cell_volume_per_destination_well_ul"])} µL normalized suspension. Two increment plates.",14,"536B7A"));Section("Calculation parameters",s);var project=Stack();project.Children.Add(ActionButton("Load configuration (JSON)",Load));project.Children.Add(ActionButton("Save configuration (JSON)",()=>Save("config")));Section("Project files",project);
        bool imported=importedWorkbook!=null;
        var source=Stack();source.Children.Add(Text($"{S(config["source_plate"])} · {F(config["source_volume_ul"])} µL per selected well",15,"153344",true));
        source.Children.Add(Text($"Place this physical source plate in slot {S(config["SOURCE_PLATE_SLOT"])}. Select 1–9 parent wells.",14,"536B7A"));
        if(!imported){
            var selected=Parents.Select(p=>S(p!["source_well"])).ToHashSet();var plate=GridOf(13);
            for(int c=1;c<=12;c++)Place(plate,Text(c.ToString(),12,"486170",true),c);
            for(int r=0;r<8;r++){string letter="ABCDEFGH"[r].ToString();Place(plate,Text(letter,12,"486170",true),0,r+1);for(int c=1;c<=12;c++){string w=letter+c;bool chosen=selected.Contains(w);var btn=ActionButton(w,()=>ChangeParents(()=>SelectManualWell(w)));btn.MinWidth=42;btn.Padding=new Thickness(3,6,3,6);btn.HorizontalAlignment=HorizontalAlignment.Stretch;btn.Background=Brush(chosen?"0C6B74":"EEF3F7");btn.Foreground=Brush(chosen?"FFFFFF":"153344");ToolTipService.SetToolTip(btn,$"{w} · {(chosen?"selected":"not selected")}");Place(plate,btn,c,r+1);}}
            source.Children.Add(Wide(plate,720));source.Children.Add(Text($"{Parents.Count} / 9 selected · teal = selected culture well. Click to add/remove; enter measured OD600 below.",13,"536B7A"));
        }
        var useLayout=new CheckBox{Content="Exclude control and unused wells using the current completed-run layout (only if it matches this workbook)"};
        source.Children.Add(useLayout);
        source.Children.Add(ActionButton("Import OD600 workbook (.xlsx)",()=>ImportSource(useLayout.IsChecked==true)));
        if(imported)source.Children.Add(ActionButton("Use manual selection instead",()=>ChangeParents(()=>{ClearImport();config["source_mode"]="manual";config["source_plate"]="Prepared source plate";})));
        Section("Select source wells",source);
        if(imported)RenderImportedSource();
        var pbody=Stack();pbody.Children.Add(Text("One negative-control pair per plate and one positive-control pair per parent per plate. Every selected parent must receive at least one column. Enter the measured OD600 and choose the number of columns. All parents use the shared source volume above.",14,"536B7A"));
        for(int i=0;i<Parents.Count;i++){
            int j=i;var p=Obj(Parents[i]);var group=Stack();group.Children.Add(Text($"Parent {i+1} · {S(p["source_well"])}",16,"153344",true));
            var pg=GridOf(2);Place(pg,Field(p,"od600","Measured OD600"),0);group.Children.Add(pg);
            var controls=new StackPanel{Orientation=Orientation.Horizontal,Spacing=10};controls.Children.Add(ActionButton("−",()=>ChangeAllocation(j,-1)));controls.Children.Add(Text($"{p["columns"]!.AsArray().Count} column(s)",15,"153344",true));controls.Children.Add(ActionButton("+",()=>ChangeAllocation(j,1)));group.Children.Add(controls);
            pbody.Children.Add(Card(group));
        }
        pbody.Children.Add(ActionButton("Recalculate allocation",()=>Navigate(0)));
        pbody.Children.Add(ActionButton("Auto allocate within parent limits",()=>Guard(async()=>{Commit();await Preview();var limits=Enumerable.Range(0,Parents.Count).Select(ParentMaximum).ToList();if(limits.Any(x=>x<1))throw new ArgumentException("At least one selected parent cannot supply one column. Review measured OD, source volume or target OD; no allocation confirmed.");var counts=Enumerable.Repeat(1,Parents.Count).ToList();int space=AvailableColumns()-Parents.Count;while(space>0){bool changed=false;for(int i=0;i<counts.Count&&space>0;i++)if(counts[i]<limits[i]){counts[i]++;space--;changed=true;}if(!changed)break;}Recolumn(counts);await Preview();Render();SetStatus("Allocation updated");})));
        Section("Parent OD600 and allocation",pbody);
        var summary=Stack();int used=Counts().Sum();summary.Children.Add(Text($"Allocated {used} / {AvailableColumns()} experimental columns · {AvailableColumns()-used} remaining · {12-AvailableColumns()} reserved for controls",16,"153344",true));
        var bar=GridOf(12);var assignments=Parents.SelectMany(p=>p!["columns"]!.AsArray().Select(_=>"P"+S(p["parent"]))).ToList();for(int c=0;c<12;c++){string lab=c<assignments.Count?assignments[c]:c<assignments.Count+12-AvailableColumns()?"Controls":"Unused";Place(bar,Text((c+1).ToString(),12,"486170",true),c);Place(bar,Tile(lab,ColorFor(lab)),c,1);}summary.Children.Add(Wide(bar,720));summary.Children.Add(Text("Controls follow the last assigned experimental column in the robot protocol. Unallocated columns are not filled.",13,"536B7A"));
        summary.Children.Add(ActionButton("Confirm allocation and continue",()=>Navigate(1)));Section("Column layout",summary);ShowIssues();
    }
    private string SubName(int i){string name=S(config[$"substrate_{i+1}_name"]).Trim();return string.IsNullOrWhiteSpace(name)?$"Substrate {i+1}":name;}
    private string ComponentName(string key){int i=Array.IndexOf(Subs,key);return i>=0?SubName(i):key;}
    private int SubstrateCount => config["substrate_count"]?.GetValue<int>()==3?3:2;
    private void RenderStocks(){
        Header("Stocks & targets","Select how many substrates to use, then enter stock concentrations and final-well targets for both increments.");
        int count=SubstrateCount;
        var mode=Stack(6);
        var selector=new ComboBox{Header="Number of substrates",ItemsSource=new[]{"2 substrates","3 substrates"},SelectedIndex=count-2,HorizontalAlignment=HorizontalAlignment.Stretch};
        mode.Children.Add(selector);mode.Children.Add(Text("Two-substrate mode excludes substrate 3 from all target concentrations and reservoir loading. Switching back to three starts substrate 3 at zero target concentration.",13,"687D8B"));Section("Substrate count",mode);
        selector.SelectionChanged+=async(_,_)=>{
            int selected=selector.SelectedIndex+2;if(selected==SubstrateCount||selected<2||selected>3||busy)return;
            await Guard(async()=>{try{Commit();config["substrate_count"]=selected;await Preview();Render();SetStatus($"{selected} substrates selected");}catch{selector.SelectedIndex=SubstrateCount-2;throw;}});
        };
        var names=Stack();var nameInputs=new TextBox[count];var labels=new List<(TextBlock label,int index,string suffix)>();
        for(int i=0;i<count;i++){var f=Field(config,$"substrate_{i+1}_name",$"Substrate {i+1} name","text");nameInputs[i]=(TextBox)f.Children[1];names.Children.Add(f);}
        Section("Substrate names",names);
        var stocks=Stack();for(int i=0;i<count;i++){var f=Field(Obj(config["stock_inputs"]![Subs[i]]),"concentration_mol_per_l",SubName(i)+" stock concentration (M)");labels.Add(((TextBlock)f.Children[0],i," stock concentration (M)"));stocks.Children.Add(f);}Section("Stock solutions",stocks);
        for(int i=0;i<3;i++){var panel=Stack();for(int j=0;j<(i==2?1:count);j++){var f=Field(Obj(i==2?config[Conditions[i]]:config["increment_concentrations"]![$"increment_{i+1}"]),Subs[j],SubName(j)+" concentration (M)");labels.Add(((TextBlock)f.Children[0],j," concentration (M)"));panel.Children.Add(f);}if(i==2)panel.Children.Add(Text("Other substrates are fixed at zero for positive controls.",13,"687D8B"));Section(ConditionLabels[i],panel);}
        for(int i=0;i<count;i++)nameInputs[i].TextChanged+=(_,_)=>{foreach(var item in labels){string name=nameInputs[item.index].Text.Trim();item.label.Text=(name.Length==0?$"Substrate {item.index+1}":name)+item.suffix;}};
        Page.Children.Add(ActionButton("Recalculate",()=>Navigate(1)));ShowIssues();
    }
    private void RenderSummary(){
        Header("Run summary","Read-only preparation checklist for the current configuration. Changes in earlier stages are reflected automatically.");
        if(report==null)return;
        var q=Obj(report["summary"]);var consumables=Stack(9);
        var counts=GridOf(3);
        Place(counts,Card(SummaryMetric(F(q["multi_tips"]),"Multichannel tips · "+F(q["multi_tip_sets"])+" sets of 8")),0);
        Place(counts,Card(SummaryMetric(F(q["single_tips"]),"Single-channel tips")),1);
        Place(counts,Card(SummaryMetric(F(q["total_tips"]),"Total individual tips")),2);
        consumables.Children.Add(counts);
        consumables.Children.Add(Text($"Tip racks to place: {F(q["configured_multi_racks"])} multichannel + {F(q["configured_single_racks"])} single-channel (all three multichannel racks required by the source protocol).",15,"153344",true));
        consumables.Children.Add(Text("4 × 96-well plates: source, normalization and two destination plates. 2 × 12-channel reservoirs: stock and combined media.",15));
        consumables.Children.Add(Text("Tip usage assumes fully stocked racks at the start of the run.",13,"687D8B"));Section("Consumables",consumables);
        var stocks=Stack(8);stocks.Children.Add(Text($"Stock reservoir · deck slot {S(config["MEDIA_RESERVOIR_SLOT"])}. Volumes include media preparation, normalization, negative-control buffer and any configured stock residual allowance ({F(q["stock_residual_ul"])} µL per used channel).",14,"536B7A"));
        stocks.Children.Add(Table(new[]{"Channel","Solution","Minimum load (µL)","Minimum load (mL)"},q["stock_rows"]!.AsArray().Select(x=>new[]{S(x!["well"]),S(x["name"]),Math.Ceiling(x["loading_ul"]!.GetValue<double>()).ToString("0",CultureInfo.InvariantCulture), (Math.Ceiling(x["loading_ul"]!.GetValue<double>())/1000).ToString("0.###",CultureInfo.InvariantCulture)})));
        stocks.Children.Add(Text("Rounded up to whole microlitres. Zero-volume channels remain empty. Verify physical recovery and fill requirements before use.",13,"687D8B"));Section("Stock solutions to load",stocks);
        var deck=Stack();deck.Children.Add(Wide(DeckMap(false),780));Section("Deck layout · read only",deck);
        Page.Children.Add(ActionButton("Continue to export",()=>Navigate(4)));ShowIssues();
    }
    private static StackPanel SummaryMetric(string value,string caption){var s=Stack(3);s.Children.Add(Text(value,30,"0C6B74",true));s.Children.Add(Text(caption,13,"536B7A"));return s;}
    private void RenderHardware(){Header("Hardware & pipetting","Original OT-2 P300 GEN2 pair and labware. Change deck assignments and liquid handling parameters; unsupported hardware is rejected.");var previous=Stack();previous.Children.Add(Text("Restore the complete experiment configuration, including parents, substrates, concentrations, deck slots and liquid handling.",14,"536B7A"));previous.Children.Add(ActionButton("Load previous experiment (JSON)",()=>LoadExperiment(2)));Section("Previous experiment",previous);var s=Stack();Fields(s,config,("RESERVOIR_LABWARE","Reservoir definition","text"),("PLATE_LABWARE","Plate definition","text"),("NORMALIZATION_PLATE_LABWARE","Normalization plate definition","text"),("MULTI_TIP_LABWARE","Multi tip rack","text"),("SINGLE_TIP_LABWARE","Single tip rack","text"),("MULTI_PIPETTE_NAME","Multichannel pipette","text"),("SINGLE_PIPETTE_NAME","Single-channel pipette","text"),("MULTI_MOUNT","Multi mount","text"),("SINGLE_MOUNT","Single mount","text"));Section("Labware and instruments",s);RenderHardwareMaps();var m=Stack();Fields(m,config,("reservoir_residual_ul","Combined reservoir residual (µL)","number"),("stock_residual_ul","Stock reservoir residual (µL)","number"),("reservoir_capacity_ul","Reservoir channel capacity (µL)","number"),("pipette_min_volume_ul","Pipette minimum (µL)","number"),("PIPETTE_MAX_VOLUME_UL","Pipette maximum (µL)","number"),("RESERVOIR_MIX_VOLUME_UL","Mix stroke maximum (µL)","number"),("MIX_REPETITIONS_RESERVOIR","Mix repetitions","int"),("ASPIRATE_RATE","Aspirate rate multiplier","number"),("DISPENSE_RATE","Dispense rate multiplier","number"),("MIX_RATE","Mix rate multiplier","number"),("ASPIRATE_DEPTH_96PLATE","96-well aspiration depth (mm)","number"),("ASPIRATE_DEPTH_RESERVOIR","Reservoir aspiration depth (mm)","number"),("ASPIRATE_RATE_FOR_POOLING","Pooling aspiration rate","number"),("MIX_FACTOR","Normalization mix fraction","number"),("TOUCH_TIP_SPEED","Touch tip speed (mm/s)","number"),("DISPENSE_HEIGHT_MM","Dispense height (mm)","number"),("BLOW_OUT_HEIGHT_MM","Blow-out height (mm)","number"));var check=new CheckBox{Content="Enable blow-out",IsChecked=config["BLOW_OUT_ENABLED"]!.GetValue<bool>()};m.Children.Add(check);edits.Add(()=>config["BLOW_OUT_ENABLED"]=check.IsChecked==true);Section("Liquid handling",m);Page.Children.Add(ActionButton("Recalculate",()=>Navigate(2)));ShowIssues();}
    private void ShowIssues(){if(report==null)return;var s=Stack(6);var errs=StageIssues(Math.Min(current,2));s.Children.Add(Text(errs.Count==0?"No blocking errors for this stage":$"{errs.Count} blocking issues",17,errs.Count==0?"1E8055":"A33131",true));foreach(var err in errs)s.Children.Add(Text("• "+err,14,"A33131"));foreach(var warn in (current>=2?report["warnings"]!.AsArray():new JsonArray()))s.Children.Add(Text(S(warn),13,"536B7A"));Page.Children.Add(Card(s));}
    private static Grid Table(string[] labels,IEnumerable<string[]> rows){var g=GridOf(labels.Length);for(int j=0;j<labels.Length;j++)Place(g,Text(labels[j],13,"486170",true),j);int i=1;foreach(var row in rows){for(int j=0;j<row.Length;j++)Place(g,Text(row[j],14),j,i);i++;}return g;}
    private static Border Tile(string label,string color)=>new(){Background=Brush(color),CornerRadius=new CornerRadius(5),Padding=new Thickness(5),MinHeight=42,Child=new TextBlock{Text=label,TextWrapping=TextWrapping.Wrap,FontSize=12,Foreground=Brush("153344"),HorizontalAlignment=HorizontalAlignment.Center,VerticalAlignment=VerticalAlignment.Center,TextAlignment=TextAlignment.Center}};
    private static string ColorFor(string label){if(label=="Unused")return "EEF3F7";if(label=="Negative")return "E0E5EA";string n=label.Replace("Positive P","").Replace("P","");if(int.TryParse(n,out int p)&&p>=1&&p<=9)return ParentColors[p-1];return "CDE3E7";}
    private async Task<string?> ChooseSave(string name,string desc,string ext){var picker=new FileSavePicker{SuggestedFileName=name};picker.FileTypeChoices.Add(desc,new List<string>{ext});InitializeWithWindow.Initialize(picker,WindowNative.GetWindowHandle(this));var file=await picker.PickSaveFileAsync();return file?.Path;}
    private async Task Save(string kind)=>await Guard(async()=>{Commit();await Preview();var saved=await EngineClient.Call(new JsonObject{{"action","configuration"},{"config",config.DeepClone()}});string body=saved["experiment_config"]!.ToJsonString(new System.Text.Json.JsonSerializerOptions{WriteIndented=true});var path=await ChooseSave("GUI_CONFIG","Experiment configuration JSON",".json");if(path!=null){await File.WriteAllTextAsync(path,body);SetStatus("Saved "+path);}Render();});
    private Task Load()=>LoadExperiment(0);
    private async Task LoadExperiment(int destination)=>await Guard(async()=>{
        var picker=new FileOpenPicker();picker.FileTypeFilter.Add(".json");InitializeWithWindow.Initialize(picker,WindowNative.GetWindowHandle(this));var file=await picker.PickSingleFileAsync();if(file==null)return;
        var candidate=JsonNode.Parse(await File.ReadAllTextAsync(file.Path))?.AsObject()??throw new ArgumentException("Invalid JSON configuration.");
        if(candidate["parent_layout"] is not JsonArray || candidate["stock_inputs"] is not JsonObject || candidate["SOURCE_PLATE_SLOT"]==null)throw new ArgumentException("Choose an experiment configuration JSON, not a calculation report or summary.");
        var result=await EngineClient.Call(new JsonObject{{"action","preview"},{"config",candidate}});
        Apply(result);ClearImport();current=destination;
        // Revalidate restored settings; do not bypass earlier blocking checks.
        for(int stage=0;stage<destination;stage++)if(StageIssues(stage).Count>0){current=stage;break;}
        Render();int issues=StageIssues(Math.Min(current,2)).Count;SetStatus("Experiment loaded · "+file.Name+(issues>0?$" · {issues} blocking issue(s)":""),issues>0);
    });
    private async Task ExportExperiment()=>await Guard(async()=>{
        Commit();await Preview();
        var response=await EngineClient.Call(new JsonObject{{"action","export"},{"config",config.DeepClone()}});
        var picker=new FolderPicker();picker.FileTypeFilter.Add("*");InitializeWithWindow.Initialize(picker,WindowNative.GetWindowHandle(this));var folder=await picker.PickSingleFolderAsync();if(folder==null)return;
        string label=S(config["experiment_label"]);var invalid=Path.GetInvalidFileNameChars();label=new string(label.Select(ch=>invalid.Contains(ch)||char.IsControl(ch)?'_':ch).ToArray()).Trim().TrimEnd('.');if(string.IsNullOrWhiteSpace(label))label="Group6";if(label.Length>60)label=label[..60];
        string stem=label+"_"+DateTime.Now.ToString("yyyyMMdd_HHmmss",CultureInfo.InvariantCulture);string path=Path.Combine(folder.Path,stem);int suffix=2;while(Directory.Exists(path)||File.Exists(path))path=Path.Combine(folder.Path,stem+"_"+suffix++);
        // Stage both files in a unique temporary sibling folder, then publish together.
        string staging=Path.Combine(folder.Path,".Group6_"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(staging);
        try{await File.WriteAllTextAsync(Path.Combine(staging,"Group6_protocol.py"),S(response["protocol"]));await File.WriteAllTextAsync(Path.Combine(staging,"GUI_CONFIG.json"),response["experiment_config"]!.ToJsonString(new System.Text.Json.JsonSerializerOptions{WriteIndented=true}));Directory.Move(staging,path);}catch{if(Directory.Exists(staging))Directory.Delete(staging,true);throw;}
        SetStatus("Experiment exported · "+path);Render();
    });
    private void RenderExport(){Header("Export experiment","Choose a destination folder. The app creates a new experiment folder containing the full Python protocol and its reusable GUI configuration.");ShowIssues();var s=Stack();s.Children.Add(Text("Group6_protocol.py  ·  Complete OT-2 protocol",15,"153344",true));s.Children.Add(Text("GUI_CONFIG.json  ·  Experiment settings only, including hardware and deck assignments",15,"153344",true));var export=ActionButton("Export experiment folder",ExportExperiment);export.IsEnabled=report?["errors"]?.AsArray().Count==0;s.Children.Add(export);Section("Export files",s);Page.Children.Add(Card(Text("Only the protocol and configuration are exported. Selected well addresses and OD600 values are saved, not the imported workbook. Check the protocol in the official simulator before use.",14,"536B7A")));}
    private JsonObject? ActivePlate => importedWorkbook is JsonObject book && importedPlate>=0 && importedPlate<book["plates"]!.AsArray().Count?Obj(book["plates"]![importedPlate]):null;
    private void ClearImport(){importedWorkbook=null;importedPlate=0;pendingWells.Clear();pendingImport=false;}
    private async Task ImportSource(bool useCurrentLayout)=>await Guard(async()=>{
        var picker=new FileOpenPicker();picker.FileTypeFilter.Add(".xlsx");InitializeWithWindow.Initialize(picker,WindowNative.GetWindowHandle(this));var file=await picker.PickSingleFileAsync();if(file==null)return;
        Commit();
        var request=new JsonObject{{"action","import_source"},{"path",file.Path}};
        if(useCurrentLayout){var preview=await EngineClient.Call(new JsonObject{{"action","preview"},{"config",config.DeepClone()}});request["layout"]=preview["report"]!["plate"]!.DeepClone();}
        var response=await EngineClient.Call(request);
        await Preview();
        importedWorkbook=Obj(response["source"].DeepClone());importedPlate=0;pendingWells.Clear();pendingImport=true;
        Render();SetStatus("OD600 workbook imported · "+file.Name+" · select wells and apply");
    });
    private async Task ChangeImportSelection(Action change)=>await Guard(async()=>{Commit();change();pendingImport=true;await Preview();Render();});
    private async Task ApplySelection()=>await Guard(async()=>{
        Commit();var book=importedWorkbook??throw new InvalidOperationException("Import a workbook first.");var plate=ActivePlate??throw new InvalidOperationException("Choose a plate first.");
        var ranked=plate["ranked"]!.AsArray().Select(S).ToList();var chosen=ranked.Where(w=>pendingWells.Contains(w)).ToList();
        if(chosen.Count<1||chosen.Count>9)throw new ArgumentException("Select 1–9 eligible wells on one source plate.");
        var parents=new JsonArray();for(int i=0;i<chosen.Count;i++){string w=chosen[i];parents.Add(new JsonObject{{"parent",i+1},{"source_well",w},{"od600",plate["od600"]![w]!.DeepClone()},{"columns",new JsonArray(JsonValue.Create(i+1))}});}
        config["parent_layout"]=parents;config["source_mode"]="imported";config["source_plate"]=S(book["workbook"])+" · "+S(plate["name"]);
        pendingImport=false;await Preview();Render();SetStatus($"{chosen.Count} selected parents · review OD600, shared source volume and allocation");
    });
    private void RenderImportedSource(){
        var book=importedWorkbook!;var chooser=Stack();
        var plateBox=new ComboBox{Header="Physical source plate / worksheet",ItemsSource=book["plates"]!.AsArray().Select(p=>S(p!["name"])).ToArray(),SelectedIndex=importedPlate};chooser.Children.Add(plateBox);
        plateBox.SelectionChanged+=async(_,_)=>{if(plateBox.SelectedIndex>=0&&plateBox.SelectedIndex!=importedPlate){int index=plateBox.SelectedIndex;await ChangeImportSelection(()=>{importedPlate=index;pendingWells.Clear();});}};
        chooser.Children.Add(Text(S(book["workbook"])+" · "+S(ActivePlate!["layout_note"]),14,"536B7A"));
        chooser.Children.Add(Text("Select wells from only one physical plate. Source volume remains the shared value entered above. Importing a new workbook replaces this preview; no history is stored.",14,"536B7A"));Section("Imported OD600 plate",chooser);
        var plate=ActivePlate!;var ranked=plate["ranked"]!.AsArray().Select(S).ToList();var eligible=ranked.ToHashSet();var pick=Stack();var count=new ComboBox{Header="Number of highest OD600 wells",ItemsSource=Enumerable.Range(1,9).ToArray(),SelectedItem=topCount};count.SelectionChanged+=(_,_)=>{if(count.SelectedItem is int n)topCount=n;};pick.Children.Add(count);
        pick.Children.Add(ActionButton("Select highest OD600 wells",()=>ChangeImportSelection(()=>{pendingWells.Clear();foreach(var w in ranked.Take(topCount))pendingWells.Add(w);})));pick.Children.Add(ActionButton("Clear selection",()=>ChangeImportSelection(()=>pendingWells.Clear())));pick.Children.Add(Text($"{pendingWells.Count} of 9 selected · {ranked.Count} eligible wells · ties broken by column then row",15,"153344",true));
        var grid=GridOf(13);for(int j=1;j<=12;j++)Place(grid,Text(j.ToString(),12,"486170",true),j);
        double max=ranked.Count==0?1:ranked.Max(w=>plate["od600"]![w]!.GetValue<double>());double min=ranked.Count==0?0:ranked.Min(w=>plate["od600"]![w]!.GetValue<double>());
        for(int r=0;r<8;r++){string letter="ABCDEFGH"[r].ToString();Place(grid,Text(letter,12,"486170",true),0,r+1);for(int j=1;j<=12;j++){string w=letter+j;string role=S(plate["roles"]![w]);var val=plate["od600"]![w];bool enabled=eligible.Contains(w);bool selected=pendingWells.Contains(w);string value=val==null?"—":val.GetValue<double>().ToString("0.000",CultureInfo.InvariantCulture);double ratio=enabled?(max==min?.5:(val!.GetValue<double>()-min)/(max-min)):0;string heat=ratio>.75?"A0D9C7":ratio>.5?"B9E5D7":ratio>.25?"D6EEE5":"E8F5EF";
            var b=new Button{Content=value,HorizontalAlignment=HorizontalAlignment.Stretch,Padding=new Thickness(3,7,3,7),MinWidth=45,IsEnabled=enabled,Background=Brush(selected?"0C6B74":enabled?heat:role.StartsWith("Positive")?"FCE9BC":"E2E8F0"),Foreground=Brush(selected?"FFFFFF":"153344"),BorderThickness=new Thickness(selected?2:1),BorderBrush=Brush(selected?"0A4851":"DCE5EC")};ToolTipService.SetToolTip(b,$"{w} · {role} · OD600 {value}");b.Click+=async(_,_)=>await ChangeImportSelection(()=>{if(!pendingWells.Remove(w)){if(pendingWells.Count>=9)throw new ArgumentException("Maximum of nine selected wells.");pendingWells.Add(w);}});Place(grid,b,j,r+1);}}
        pick.Children.Add(Wide(grid,820));pick.Children.Add(Text("Teal = selected · pale green = eligible (darker for larger OD) · amber/grey = controls or unused. Known controls and non-positive OD values cannot be selected. Without a verified layout, manually exclude controls and unused wells.",13,"536B7A"));
        var selectedRows=ranked.Where(w=>pendingWells.Contains(w)).Select(w=>new[]{w,F(plate["od600"]![w]),S(plate["roles"]![w])});pick.Children.Add(Table(["Selected well","OD600","Role"],selectedRows));var apply=ActionButton("Use selected wells as parents",ApplySelection);apply.IsEnabled=pendingWells.Count>=1&&pendingWells.Count<=9;pick.Children.Add(apply);pick.Children.Add(Text(pendingImport?"Selection not yet applied. Click Use selected wells as parents before continuing.":"Selection applied. You can edit measured OD600 and column allocations below.",14,pendingImport?"A33131":"1E8055"));pick.Children.Add(Text("Selection does not guarantee available culture volume. The planning page retains safety and source-volume checks; no protocol is exported while these checks fail.",14,"536B7A"));Section("Rank and select parent wells",pick);
    }

}
