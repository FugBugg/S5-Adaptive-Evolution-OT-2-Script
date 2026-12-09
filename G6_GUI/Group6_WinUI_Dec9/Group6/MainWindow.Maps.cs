using System.Globalization;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Shapes;
using System.Text.Json.Nodes;

namespace Group6;
public sealed partial class MainWindow
{
    private static readonly string[] DefaultSlots = ["4","5","6","7","10","1","2","3","8","9"];
    private static readonly string[] StockKeys = ["SUBSTRATE_1","SUBSTRATE_2","SUBSTRATE_3","BUFFER"];
    private string[] ActiveStockKeys => SubstrateCount==2?new[]{"SUBSTRATE_1","SUBSTRATE_2","BUFFER"}:StockKeys;
    private static readonly string[] MixKeys = ["CARBON_STEP_1","CARBON_STEP_2","SUBSTRATE_1_ONLY"];
    private static readonly string[] StockColors = ["B8E2DB","A8D4E7","F4D796","D8EAD9"];
    private static readonly string[] MixColors = ["C8E1EB","B9E2DB","F4D796"];
    private static TextBlock CenterLabel(string text,double size=12,bool bold=false){var t=Text(text,size,"153344",bold);t.HorizontalAlignment=HorizontalAlignment.Center;t.VerticalAlignment=VerticalAlignment.Center;t.TextAlignment=TextAlignment.Center;return t;}
    private static Border LabwareFrame(UIElement content,double padding=7)=>new(){Child=content,Background=Brush("FFFFFF"),BorderBrush=Brush("19394C"),BorderThickness=new Thickness(2),CornerRadius=new CornerRadius(8),Padding=new Thickness(padding)};
    private static Border Chamber(string color,UIElement? child=null)=>new(){Child=child,Background=Brush(color),BorderBrush=Brush("26485A"),BorderThickness=new Thickness(1.3),CornerRadius=new CornerRadius(5)};
    private string ReservoirLabel(string key,bool stock,bool shortLabel){
        if(key=="Empty")return shortLabel?"—":"Empty";
        if(stock){int n=Array.IndexOf(StockKeys,key);return n==3?"Buffer":n>=0?(shortLabel?"S"+(n+1):"S"+(n+1)+" · "+SubName(n)):key;}
        return key switch {"CARBON_STEP_1"=>shortLabel?"I1":"Increment 1","CARBON_STEP_2"=>shortLabel?"I2":"Increment 2","SUBSTRATE_1_ONLY"=>shortLabel?"PC":"Positive control",_=>key};
    }
    private string ReservoirColor(string key,bool stock){int i=Array.IndexOf(stock?StockKeys:MixKeys,key);return i<0?"E7EDF0":(stock?StockColors:MixColors)[i];}
    private FrameworkElement ReservoirMap(string mapKey,bool compact){
        bool stock=mapKey=="MEDIA_RESERVOIR_WELLS";var mapping=Obj(config[mapKey]);var channels=GridOf(12);channels.ColumnSpacing=compact?2:5;channels.RowSpacing=3;
        for(int j=1;j<=12;j++){string well="A"+j;string key=mapping.FirstOrDefault(p=>S(p.Value)==well).Key??"Empty";
            if(stock&&!ActiveStockKeys.Contains(key))key="Empty";
            if(!compact)Place(channels,CenterLabel(well,12,true),j-1);
            var label=CenterLabel(ReservoirLabel(key,stock,true),compact?9:14,true);var chamber=Chamber(ReservoirColor(key,stock),label);chamber.Height=compact?50:104;ToolTipService.SetToolTip(chamber,$"{well} · {ReservoirLabel(key,stock,false)}");Place(channels,chamber,j-1,compact?0:1);
        }
        return LabwareFrame(channels,compact?5:10);
    }
    private FrameworkElement PlateMap(string type,bool compact){
        var plate=GridOf(compact?12:13);plate.ColumnSpacing=compact?2:6;plate.RowSpacing=compact?2:5;
        var selected=Parents.GroupBy(p=>S(p!["source_well"])).ToDictionary(g=>g.Key,g=>"P"+S(g.First()!["parent"]));
        if(!compact)for(int j=1;j<=12;j++)Place(plate,CenterLabel(j.ToString(),12,true),j);
        for(int r=0;r<8;r++){
            string letter="ABCDEFGH"[r].ToString();if(!compact)Place(plate,CenterLabel(letter,12,true),0,r+1);
            for(int j=1;j<=12;j++){
                string well=letter+j;string role=type switch{"tips"=>"Tip", "source"=>selected.GetValueOrDefault(well,"Unused"),"normalization"=>j<=Parents.Count?"P"+j:"Unused",_=>S(report?["plate"]?[well])};
                if(role.Length==0)role="Unused";
                string color=role=="Tip"?"F7F9FA":role=="Negative"?"CFD9E2":role.StartsWith("Positive")?"F7D991":role=="Unused"?"EEF3F5":ColorFor(role);
                string mark=role=="Unused"?"":role=="Negative"?"−":role.StartsWith("Positive P")?role.Replace("Positive P","+"):role=="Tip"?"":role;
                var cell=new Border{Background=Brush(color),BorderBrush=Brush(role=="Unused"||role=="Tip"?"A9BAC5":"597C8B"),BorderThickness=new Thickness(compact ? 0.65 : 1.0),CornerRadius=new CornerRadius(compact?6:16),Height=compact?8:30,Child=compact?null:CenterLabel(mark,12,true)};
                ToolTipService.SetToolTip(cell,$"{well} · {role}");Place(plate,cell,compact?j-1:j,compact?r:r+1);
            }
        }
        return LabwareFrame(plate,compact?5:10);
    }
    private FrameworkElement DeckIcon(int idx){
        if(idx<0){var empty=CenterLabel("Empty",15);empty.Foreground=Brush("8295A2");return new Border{Child=empty,Height=82,BorderBrush=Brush("C2D0D7"),BorderThickness=new Thickness(1),CornerRadius=new CornerRadius(7)};}
        if(idx==4||idx==3)return ReservoirMap(idx==3?"MEDIA_RESERVOIR_WELLS":"COMBINED_RESERVOIR_WELLS",true);
        if(idx>=5&&idx<=8)return PlateMap("tips",true);
        return PlateMap(idx==0?"source":idx==9?"normalization":"destination",true);
    }
    private static bool OptionalRack(int idx)=>false;
    private int SlotIndex(int slot)=>Array.FindIndex(SlotKeys,k=>S(config[k])==slot.ToString(CultureInfo.InvariantCulture));
    private void MoveSlot(int slot,int idx){
        int previous=SlotIndex(slot);if(idx==previous)return;
        if(idx<0){
            if(previous<0)return;
            if(OptionalRack(previous)){config[SlotKeys[previous]]=null;return;}
            int vacant=Enumerable.Range(1,11).FirstOrDefault(n=>SlotIndex(n)<0);
            if(vacant>0)config[SlotKeys[previous]]=vacant.ToString(CultureInfo.InvariantCulture);
            return;
        }
        string old=S(config[SlotKeys[idx]]);
        if(previous>=0){
            if(old.Length>0)config[SlotKeys[previous]]=old;
            else if(OptionalRack(previous))config[SlotKeys[previous]]=null;
            else {int vacant=Enumerable.Range(1,11).FirstOrDefault(n=>SlotIndex(n)<0);if(vacant==0)return;config[SlotKeys[previous]]=vacant.ToString(CultureInfo.InvariantCulture);}
        }
        config[SlotKeys[idx]]=slot.ToString(CultureInfo.InvariantCulture);
    }
    private FrameworkElement DeckMap(bool editable,Action? refresh=null){
        var deck=GridOf(3);deck.RowSpacing=8;deck.ColumnSpacing=8;
        for(int row=0;row<4;row++)for(int c=0;c<3;c++){
            int slot=(3-row)*3+c+1;int idx=SlotIndex(slot);var inner=Stack(5);var label=Text($"{slot:00}  ·  "+(slot==12?"Fixed waste":idx<0?"Empty":SlotNames[idx]),14,"19394C",true);inner.Children.Add(label);
            if(slot==12){var trash=Chamber("E7EDF0",CenterLabel("TRASH",17,true));trash.Height=82;inner.Children.Add(trash);}else{
                inner.Children.Add(DeckIcon(idx));
                if(editable){var select=new ComboBox{ItemsSource=new[]{"Empty"}.Concat(SlotNames).ToArray(),SelectedIndex=idx+1,HorizontalAlignment=HorizontalAlignment.Stretch,MinWidth=0};inner.Children.Add(select);select.SelectionChanged+=(_,_)=>{if(select.SelectedIndex>=0&&select.SelectedIndex-1!=SlotIndex(slot)){MoveSlot(slot,select.SelectedIndex-1);refresh?.Invoke();}};}
            }
            var card=new Border{Child=inner,Padding=new Thickness(8),Background=Brush("F7FAFC"),BorderBrush=Brush("A5B8C4"),BorderThickness=new Thickness(1),CornerRadius=new CornerRadius(9)};Place(deck,card,c,row);
        }
        return deck;
    }
    private FrameworkElement ReservoirEditor(string mapKey,Action refresh){
        bool stock=mapKey=="MEDIA_RESERVOIR_WELLS";var keys=stock?ActiveStockKeys:MixKeys;var mapping=Obj(config[mapKey]);var result=Stack(8);result.Children.Add(Wide(ReservoirMap(mapKey,false),720));var selectors=GridOf(2);
        for(int i=0;i<keys.Length;i++){
            string key=keys[i];var choices=Enumerable.Range(1,12).Select(j=>"A"+j).ToArray();var control=new ComboBox{Header=ReservoirLabel(key,stock,false),ItemsSource=choices,SelectedItem=S(mapping[key]),HorizontalAlignment=HorizontalAlignment.Stretch};Place(selectors,control,i%2,i/2);
            control.SelectionChanged+=(_,_)=>{if(control.SelectedItem is not string target||target==S(mapping[key]))return;string previous=S(mapping[key]);string? occupied=(stock?StockKeys:MixKeys).FirstOrDefault(k=>k!=key&&S(mapping[k])==target);if(occupied!=null)mapping[occupied]=previous;mapping[key]=target;refresh();};
        }
        result.Children.Add(selectors);return result;
    }
    private void RenderHardwareMaps(){
        var deck=Stack();deck.Children.Add(Text("Choose labware in a numbered slot to move or swap it. All three multichannel racks are required by the annotated protocol; selecting Empty moves required labware to the vacant slot. Slot 12 is fixed waste.",13,"687D8B"));var tipHost=Stack(4);deck.Children.Add(tipHost);var deckHost=Stack();deck.Children.Add(deckHost);
        void RefreshDeck(){tipHost.Children.Clear();int sets=Parents.Count+3;int racks=1+(config["MULTI_TIP_SLOT_2"]!=null?1:0)+(config["MULTI_TIP_SLOT_3"]!=null?1:0);tipHost.Children.Add(Text($"Tips required: {sets*8} multichannel tips ({sets} sets of 8) · {2*Parents.Count+3} single-channel tips",16,"153344",true));tipHost.Children.Add(Text($"Tip racks: {racks} multichannel · 1 single-channel. The annotated protocol loads three multichannel racks even when fewer tips are used.",13,"687D8B"));deckHost.Children.Clear();deckHost.Children.Add(Wide(DeckMap(true,RefreshDeck),780));}
        RefreshDeck();deck.Children.Add(ActionButton("Restore default deck",()=>{for(int i=0;i<SlotKeys.Length;i++)config[SlotKeys[i]]=JsonValue.Create(DefaultSlots[i]);RefreshDeck();return Task.CompletedTask;}));Section("Deck slots · graphical assignment",deck);
        var reservoirs=Stack();var stockHost=Stack();var mixHost=Stack();
        void RefreshReservoirs(){stockHost.Children.Clear();mixHost.Children.Clear();stockHost.Children.Add(ReservoirEditor("MEDIA_RESERVOIR_WELLS",RefreshReservoirs));mixHost.Children.Add(ReservoirEditor("COMBINED_RESERVOIR_WELLS",RefreshReservoirs));RefreshDeck();}
        reservoirs.Children.Add(Text("Select a channel for each stock or mix. Choosing an occupied channel swaps assignments. Unassigned channels remain empty.",13,"687D8B"));reservoirs.Children.Add(Text("Stock reservoir",16,"153344",true));reservoirs.Children.Add(stockHost);reservoirs.Children.Add(Text("Combined reservoir",16,"153344",true));reservoirs.Children.Add(mixHost);RefreshReservoirs();
        reservoirs.Children.Add(ActionButton("Restore default reservoir assignments",()=>{for(int i=0;i<StockKeys.Length;i++)config["MEDIA_RESERVOIR_WELLS"]![StockKeys[i]]="A"+(i+1);for(int i=0;i<MixKeys.Length;i++)config["COMBINED_RESERVOIR_WELLS"]![MixKeys[i]]="A"+(i+1);RefreshReservoirs();return Task.CompletedTask;}));Section("Reservoir channels · graphical assignment",reservoirs);
    }
}
