"use client"

import { useState, useEffect } from "react";
import { CreditCard, AlertTriangle, CheckCircle, Search, Calendar, Car } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { getEvidenceRecords } from "@/services/api";
import { EvidenceRecord } from "@/types";
import { format } from "date-fns";
import { toast } from "sonner";

export default function UserPortalPage() {
  const [records, setRecords] = useState<EvidenceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");

  useEffect(() => {
    getEvidenceRecords()
      .then(data => {
        // For the user portal, we only show records that are relevant (e.g. Verified or Issued)
        // and we simulate that these belong to the current user's vehicles.
        const userRecords = data.filter(r => r.status === 'Verified' || r.status === 'Issued' || r.status === 'Pending Review');
        setRecords(userRecords);
        setLoading(false);
      })
      .catch(error => {
        console.error("Failed to fetch user records:", error);
        setLoading(false);
      });
  }, []);

  const handlePayFine = (id: string) => {
    toast.success(`Payment successful for fine ID ${id.toUpperCase()}`, {
      description: "A receipt has been sent to your registered email.",
    });
    // Remove the record locally or mark it paid
    setRecords(prev => prev.filter(r => r.id !== id));
  };

  const filteredRecords = records.filter(r => 
    r.vehicleNumber.toLowerCase().includes(searchQuery.toLowerCase()) ||
    r.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="flex flex-col gap-8 max-w-5xl mx-auto w-full">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">My Vehicles & Fines</h1>
        <p className="text-muted-foreground">View your registered vehicles, pending traffic violations, and pay fines securely.</p>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Card className="border-border bg-card/40 backdrop-blur-md shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Pending Fines</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-foreground">{records.length}</div>
            <p className="text-xs text-muted-foreground mt-1 text-destructive flex items-center gap-1">
              <AlertTriangle className="w-3 h-3" /> Requires attention
            </p>
          </CardContent>
        </Card>
        
        <Card className="border-border bg-card/40 backdrop-blur-md shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Total Due</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-foreground">₹ {records.length * 1000}</div>
            <p className="text-xs text-muted-foreground mt-1">Calculated based on pending violations</p>
          </CardContent>
        </Card>

        <Card className="border-border bg-card/40 backdrop-blur-md shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Registered Vehicles</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-foreground">2</div>
            <p className="text-xs text-emerald-500 mt-1 flex items-center gap-1">
              <CheckCircle className="w-3 h-3" /> All verified
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-semibold tracking-tight">Violation History</h2>
          <div className="relative w-full max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              type="search"
              placeholder="Search by vehicle number..."
              className="pl-9 bg-background/50 border-border"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center space-y-3 py-12 border border-border rounded-xl bg-card/20">
            <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin" />
            <p className="text-muted-foreground text-sm">Loading your violation history...</p>
          </div>
        ) : filteredRecords.length === 0 ? (
          <div className="flex flex-col items-center justify-center space-y-3 py-16 border border-border rounded-xl bg-card/20 text-center px-4">
            <div className="w-12 h-12 rounded-full bg-emerald-500/10 flex items-center justify-center mb-2">
              <CheckCircle className="w-6 h-6 text-emerald-500" />
            </div>
            <h3 className="text-lg font-medium">No Pending Violations</h3>
            <p className="text-muted-foreground text-sm max-w-md">Great job! You have no pending traffic violations for your registered vehicles.</p>
          </div>
        ) : (
          <div className="grid gap-4">
            {filteredRecords.map((record) => (
              <Card key={record.id} className="overflow-hidden border-border bg-card/40 backdrop-blur-md shadow-sm transition-all hover:shadow-md">
                <div className="flex flex-col md:flex-row">
                  <div className="md:w-48 shrink-0 relative bg-black/80">
                    <img 
                      src={record.thumbnailUrl || "https://via.placeholder.com/300x200?text=Evidence"} 
                      alt="Violation Evidence" 
                      className="w-full h-full object-cover aspect-video md:aspect-auto"
                    />
                    <div className="absolute top-2 right-2 md:hidden">
                      <Badge variant="destructive" className="shadow-lg">Unpaid</Badge>
                    </div>
                  </div>
                  
                  <div className="flex-1 p-5 flex flex-col justify-between">
                    <div>
                      <div className="flex justify-between items-start mb-2">
                        <div className="flex items-center gap-2">
                          <Car className="w-4 h-4 text-muted-foreground" />
                          <Badge variant="outline" className="font-mono bg-primary/5 text-primary border-primary/20">
                            {record.vehicleNumber}
                          </Badge>
                          <Badge variant="outline" className="bg-destructive/10 text-destructive border-destructive/20 hidden md:inline-flex">
                            Unpaid Fine
                          </Badge>
                        </div>
                        <span className="text-sm font-medium text-foreground">₹ 1000</span>
                      </div>
                      
                      <h3 className="text-lg font-semibold mt-1">{record.violationType}</h3>
                      
                      <div className="flex flex-wrap gap-x-4 gap-y-2 mt-3 text-sm text-muted-foreground">
                        <span className="flex items-center gap-1.5">
                          <Calendar className="w-3.5 h-3.5" />
                          {format(new Date(record.timestamp), 'MMM d, yyyy • h:mm a')}
                        </span>
                        <span className="flex items-center gap-1.5">
                          <Search className="w-3.5 h-3.5" />
                          Ref: {record.id.toUpperCase()}
                        </span>
                      </div>
                    </div>
                    
                    <div className="mt-5 flex flex-col sm:flex-row gap-3 pt-4 border-t border-border/50">
                      <Button 
                        onClick={() => handlePayFine(record.id)} 
                        className="w-full sm:w-auto gap-2 bg-primary hover:bg-primary/90 text-primary-foreground shadow-[0_0_15px_rgba(0,229,255,0.3)]"
                      >
                        <CreditCard className="w-4 h-4" />
                        Pay Fine Now
                      </Button>
                      <Button variant="outline" className="w-full sm:w-auto border-border bg-transparent hover:bg-secondary">
                        View Full Evidence
                      </Button>
                    </div>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
