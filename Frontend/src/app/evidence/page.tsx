"use client"

import { useEffect, useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Camera } from "lucide-react";
import { getEvidenceRecords } from "@/services/api";
import { EvidenceRecord } from "@/types";

export default function EvidencePage() {
  const [records, setRecords] = useState<EvidenceRecord[]>([]);

  useEffect(() => {
    getEvidenceRecords()
      .then(data => {
        setRecords(data);
      })
      .catch(error => {
        console.error("Failed to load evidence records:", error);
      });
  }, []);

  return (
    <div className="flex flex-col gap-8 max-w-6xl mx-auto">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Evidence Gallery</h1>
        <p className="text-muted-foreground mt-1">Visual grid of all captured and processed violations.</p>
      </div>
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {records.map((record) => (
          <Card key={record.id} className="border-border bg-card/50 overflow-hidden group cursor-pointer hover:border-primary/50 transition-colors shadow-sm hover:shadow-[0_0_15px_rgba(0,229,255,0.15)]">
            <div className="aspect-square relative overflow-hidden bg-black/80">
              <img src={record.fullImageUrl || record.thumbnailUrl} alt="Evidence" className="w-full h-full object-cover opacity-70 group-hover:scale-110 transition-transform duration-700 group-hover:opacity-100" />
              <Badge className="absolute top-3 right-3 bg-black/60 text-white border-none backdrop-blur-md shadow-lg font-mono">{record.id.slice(-6)}</Badge>
              <div className="absolute bottom-3 left-3 flex items-center gap-1.5 text-xs text-white/80 bg-black/50 px-2 py-1 rounded backdrop-blur-sm">
                <Camera className="w-3 h-3" /> {record.cameraInfo}
              </div>
            </div>
            <CardContent className="p-4 bg-card/80 backdrop-blur-sm">
              <p className="font-semibold text-foreground truncate text-sm">{record.violationType}</p>
              <p className="text-xs text-muted-foreground mt-1">{new Date(record.timestamp).toLocaleString()}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
