"use client"

import { useEffect, useState } from "react";
import { ArrowLeft, Download, ShieldCheck, Camera, CarFront } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getEvidenceById, updateEvidenceStatus } from "@/services/api";
import { EvidenceRecord } from "@/types";
import { format } from "date-fns";
import { useParams, useRouter } from "next/navigation";

export default function ViolationDetail() {
  const params = useParams();
  const router = useRouter();
  const [record, setRecord] = useState<EvidenceRecord | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (params.id) {
      getEvidenceById(params.id as string).then(data => {
        setRecord(data);
        setLoading(false);
      }).catch(err => {
        console.error(err);
        setLoading(false);
      });
    }
  }, [params.id]);

  const handleVerify = async () => {
    if (!record) return;
    try {
      await updateEvidenceStatus(record.id, 'Issued');
      setRecord({ ...record, status: 'Issued' });
    } catch (e) {
      console.error(e);
    }
  };

  if (loading) {
    return <div className="p-8 text-center text-muted-foreground">Loading forensic record...</div>;
  }

  if (!record) {
    return <div className="p-8 text-center text-destructive">Record not found.</div>;
  }

  return (
    <div className="flex flex-col gap-6 max-w-5xl mx-auto">
      <div className="flex items-center gap-4">
        <Link href="/records">
          <Button variant="ghost" size="icon" className="hover:bg-secondary">
            <ArrowLeft className="w-5 h-5" />
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2 text-foreground">
            Evidence <span className="font-mono text-primary bg-primary/10 px-2 py-0.5 rounded border border-primary/20">{record.id.slice(0,8).toUpperCase()}</span>
            <Badge variant="outline" className={
              record.status === 'Verified' || record.status === 'Issued' ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20' : 
              record.status === 'Rejected' ? 'bg-destructive/10 text-destructive border-destructive/20' : 
              'bg-amber-500/10 text-amber-500 border-amber-500/20'
            }>
              {record.status}
            </Badge>
          </h1>
          <p className="text-muted-foreground text-sm mt-1">Captured on {format(new Date(record.timestamp), 'MMM d, yyyy HH:mm:ss')}</p>
        </div>
        <div className="ml-auto flex gap-2">
          <Button variant="outline" className="border-border"><Download className="w-4 h-4 mr-2" /> Export</Button>
          <Button onClick={handleVerify} disabled={record.status === 'Issued'} className="bg-emerald-600 hover:bg-emerald-700 text-white shadow-[0_0_15px_rgba(5,150,105,0.4)]">
            <ShieldCheck className="w-4 h-4 mr-2" /> {record.status === 'Issued' ? 'Issued' : 'Verify & Issue'}
          </Button>
        </div>
      </div>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="col-span-2 space-y-6">
          <Card className="border-border bg-card/50 overflow-hidden shadow-sm">
            <div className="aspect-video relative bg-black flex items-center justify-center group">
              <img src={record.fullImageUrl || record.thumbnailUrl} alt="Violation" className="w-full h-full object-contain opacity-80 group-hover:scale-105 transition-transform duration-700" />
            </div>
          </Card>
        </div>
        
        <div className="space-y-6">
          <Card className="border-border bg-card/50 backdrop-blur-md">
             <CardHeader>
               <CardTitle>Forensic Details</CardTitle>
             </CardHeader>
             <CardContent className="space-y-5">
               <div className="p-3 bg-secondary/30 rounded-lg border border-border/50">
                 <p className="text-xs text-muted-foreground uppercase tracking-wider font-semibold mb-1">Violation Category</p>
                 <p className="font-medium text-destructive flex items-center gap-2">{record.violationType}</p>
               </div>
               <div className="p-3 bg-secondary/30 rounded-lg border border-border/50">
                 <p className="text-xs text-muted-foreground uppercase tracking-wider font-semibold mb-1">Vehicle License</p>
                 <Badge variant="outline" className="font-mono text-base border-primary/50 text-primary mt-1 shadow-inner">{record.vehicleNumber}</Badge>
               </div>
               <div className="p-3 bg-secondary/30 rounded-lg border border-border/50">
                 <p className="text-xs text-muted-foreground uppercase tracking-wider font-semibold mb-1">Capture Node</p>
                 <p className="flex items-center gap-2 text-sm text-foreground"><Camera className="w-4 h-4 text-primary" /> {record.cameraInfo} ({record.location})</p>
               </div>
               <div className="p-3 bg-secondary/30 rounded-lg border border-border/50">
                 <p className="text-xs text-muted-foreground uppercase tracking-wider font-semibold mb-1">Neural Net Confidence</p>
                 <div className="flex items-center gap-3 mt-2">
                   <div className="w-full h-2 bg-secondary rounded-full overflow-hidden">
                     <div className="h-full bg-primary shadow-[0_0_5px_rgba(0,229,255,1)]" style={{ width: `${record.confidence * 100}%` }} />
                   </div>
                   <span className="text-sm font-bold text-primary">{(record.confidence * 100).toFixed(1)}%</span>
                 </div>
               </div>
             </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
