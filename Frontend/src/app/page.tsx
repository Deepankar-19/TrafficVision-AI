"use client"

import { 
  Card, 
  CardContent, 
  CardDescription, 
  CardHeader, 
  CardTitle 
} from "@/components/ui/card";
import { 
  Activity, 
  Camera, 
  CarFront, 
  CheckCircle2, 
  Clock, 
  Target,
  AlertTriangle
} from "lucide-react";
import { 
  Area, 
  AreaChart, 
  ResponsiveContainer, 
  Tooltip, 
  XAxis, 
  YAxis, 
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  Legend
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { useEffect, useState } from "react";
import { getEvidenceRecords } from "@/services/api";
import { EvidenceRecord } from "@/types";

const kpis = [
  { title: "Total Violations", value: "124,592", icon: CarFront, trend: "+12.5%", trendUp: true },
  { title: "Violations Today", value: "842", icon: Activity, trend: "+4.1%", trendUp: true },
  { title: "Detection Accuracy", value: "99.4%", icon: Target, trend: "+0.2%", trendUp: true },
  { title: "OCR Success Rate", value: "98.7%", icon: CheckCircle2, trend: "+1.1%", trendUp: true },
  { title: "Active Cameras", value: "412/420", icon: Camera, trend: "-2", trendUp: false },
  { title: "Avg Processing Time", value: "142ms", icon: Clock, trend: "-12ms", trendUp: true },
];

const trendData = [
  { time: "00:00", violations: 120 },
  { time: "04:00", violations: 45 },
  { time: "08:00", violations: 890 },
  { time: "12:00", violations: 650 },
  { time: "16:00", violations: 1100 },
  { time: "20:00", violations: 430 },
  { time: "24:00", violations: 90 },
];

const violationTypeData = [
  { name: 'Wrong Side', value: 400, color: 'oklch(0.6 0.15 20)' },
  { name: 'No Helmet', value: 300, color: 'oklch(0.7 0.15 40)' },
  { name: 'Speeding', value: 300, color: 'oklch(0.7 0.15 200)' },
  { name: 'Triple Riding', value: 200, color: 'oklch(0.8 0.15 100)' },
  { name: 'Other', value: 100, color: 'oklch(0.5 0.1 250)' },
];

const performanceData = [
  { node: 'Node 1', processingTime: 120, accuracy: 99.1 },
  { node: 'Node 2', processingTime: 140, accuracy: 98.5 },
  { node: 'Node 3', processingTime: 110, accuracy: 99.5 },
  { node: 'Node 4', processingTime: 160, accuracy: 97.8 },
  { node: 'Node 5', processingTime: 135, accuracy: 98.9 },
];

const CustomTooltip = ({ active, payload, label }: any) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-card/90 backdrop-blur-md border border-border p-3 rounded-lg shadow-xl">
        <p className="text-sm font-medium text-foreground mb-2">{label}</p>
        {payload.map((entry: any, index: number) => (
          <div key={`item-${index}`} className="flex items-center gap-2 text-sm">
            <div className="w-2 h-2 rounded-full" style={{ backgroundColor: entry.color }} />
            <span className="text-muted-foreground">{entry.name}:</span>
            <span className="font-semibold" style={{ color: entry.color }}>
              {entry.value}
              {entry.name === 'Accuracy (%)' ? '%' : ''}
              {entry.name === 'Processing Time (ms)' ? 'ms' : ''}
            </span>
          </div>
        ))}
      </div>
    );
  }
  return null;
};

export default function Dashboard() {
  const [liveDetections, setLiveDetections] = useState<EvidenceRecord[]>([]);

  useEffect(() => {
    getEvidenceRecords()
      .then(data => {
        setLiveDetections(data.slice(0, 5));
      })
      .catch(error => {
        console.error("Failed to load live detections:", error);
      });
  }, []);

  return (
    <div className="flex flex-col gap-8 pb-10">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Dashboard</h1>
        <p className="text-muted-foreground mt-1">Executive overview of traffic intelligence systems.</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {kpis.map((kpi) => (
          <Card key={kpi.title} className="bg-card/50 backdrop-blur-sm border-border hover:border-primary/50 transition-all duration-300 hover:shadow-[0_0_20px_rgba(var(--primary),0.1)] group cursor-default">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground group-hover:text-foreground transition-colors">
                {kpi.title}
              </CardTitle>
              <div className="p-2 bg-primary/10 rounded-full group-hover:bg-primary/20 transition-colors">
                <kpi.icon className="h-4 w-4 text-primary" />
              </div>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-foreground">{kpi.value}</div>
              <p className={`text-xs mt-1 font-medium flex items-center gap-1 ${kpi.trendUp ? 'text-emerald-500' : 'text-destructive'}`}>
                {kpi.trendUp ? (
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>
                ) : (
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/><polyline points="16 17 22 17 22 11"/></svg>
                )}
                {kpi.trend} from last period
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-7">
        <Card className="col-span-2 lg:col-span-5 bg-card/50 backdrop-blur-sm border-border hover:border-border/80 transition-colors shadow-sm">
          <CardHeader>
            <CardTitle className="text-foreground">Violation Trends</CardTitle>
            <CardDescription>Daily violation detection frequency across all camera nodes.</CardDescription>
          </CardHeader>
          <CardContent className="h-[350px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trendData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorViolations" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="oklch(0.7 0.15 200)" stopOpacity={0.4}/>
                    <stop offset="95%" stopColor="oklch(0.7 0.15 200)" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <XAxis dataKey="time" stroke="#888888" fontSize={12} tickLine={false} axisLine={false} dy={10} />
                <YAxis stroke="#888888" fontSize={12} tickLine={false} axisLine={false} tickFormatter={(value) => `${value}`} dx={-10} />
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                <Tooltip content={<CustomTooltip />} cursor={{ stroke: 'hsl(var(--muted-foreground))', strokeWidth: 1, strokeDasharray: '4 4' }} />
                <Area 
                  type="monotone" 
                  dataKey="violations" 
                  name="Violations"
                  stroke="oklch(0.7 0.15 200)" 
                  strokeWidth={3} 
                  fillOpacity={1} 
                  fill="url(#colorViolations)" 
                  activeDot={{ r: 6, fill: 'oklch(0.7 0.15 200)', stroke: 'hsl(var(--background))', strokeWidth: 2 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card className="col-span-2 lg:col-span-2 bg-card/50 backdrop-blur-sm border-border hover:border-border/80 transition-colors shadow-sm">
          <CardHeader>
            <CardTitle className="text-foreground">Violations by Type</CardTitle>
            <CardDescription>Distribution of detected categories.</CardDescription>
          </CardHeader>
          <CardContent className="h-[350px] flex flex-col items-center justify-center">
            <ResponsiveContainer width="100%" height="80%">
              <PieChart>
                <Pie
                  data={violationTypeData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={90}
                  paddingAngle={5}
                  dataKey="value"
                  stroke="none"
                >
                  {violationTypeData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip content={<CustomTooltip />} />
                <Legend 
                  verticalAlign="bottom" 
                  height={36} 
                  iconType="circle"
                  formatter={(value, entry: any) => <span className="text-xs text-muted-foreground">{value}</span>}
                />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-7">
        <Card className="col-span-2 lg:col-span-4 bg-card/50 backdrop-blur-sm border-border hover:border-border/80 transition-colors shadow-sm">
          <CardHeader>
            <CardTitle className="text-foreground">Node Performance Overview</CardTitle>
            <CardDescription>Processing time and accuracy per inference node.</CardDescription>
          </CardHeader>
          <CardContent className="h-[350px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={performanceData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <XAxis dataKey="node" stroke="#888888" fontSize={12} tickLine={false} axisLine={false} dy={10} />
                <YAxis yAxisId="left" orientation="left" stroke="#888888" fontSize={12} tickLine={false} axisLine={false} dx={-10} />
                <YAxis yAxisId="right" orientation="right" stroke="#888888" fontSize={12} tickLine={false} axisLine={false} dx={10} />
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: 'hsl(var(--muted)/0.3)' }} />
                <Legend 
                  verticalAlign="top" 
                  height={36} 
                  iconType="circle"
                  wrapperStyle={{ fontSize: '12px', color: 'hsl(var(--muted-foreground))' }}
                />
                <Bar yAxisId="left" dataKey="processingTime" name="Processing Time (ms)" fill="oklch(0.5 0.1 250)" radius={[4, 4, 0, 0]} />
                <Bar yAxisId="right" dataKey="accuracy" name="Accuracy (%)" fill="oklch(0.7 0.15 150)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card className="col-span-2 lg:col-span-3 bg-card/50 backdrop-blur-sm border-border hover:border-border/80 transition-colors shadow-sm">
          <CardHeader>
            <CardTitle className="text-foreground flex items-center justify-between">
              Recent Detections
              <Badge variant="outline" className="bg-primary/10 text-primary border-primary/20 animate-pulse">Live</Badge>
            </CardTitle>
            <CardDescription>Live feed from edge devices.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {liveDetections.length > 0 ? liveDetections.map((detection) => (
                <div key={detection.id} className="flex items-center group relative p-3 rounded-lg border border-transparent hover:border-border hover:bg-muted/30 transition-all duration-300">
                  <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center text-primary shrink-0">
                    <AlertTriangle className="w-5 h-5" />
                  </div>
                  <div className="ml-4 space-y-1 flex-1">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-semibold leading-none text-foreground">{detection.vehicleNumber}</p>
                      <Badge variant="outline" className="text-xs text-emerald-500 border-emerald-500/30 bg-emerald-500/10">
                        {(detection.confidence * 100).toFixed(0)}%
                      </Badge>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      {detection.violationType}
                    </p>
                    <div className="flex items-center gap-2 text-[11px] text-muted-foreground/80 mt-1">
                      <Clock className="w-3 h-3" />
                      {new Date(detection.timestamp).toLocaleTimeString()}
                      <span className="w-1 h-1 rounded-full bg-muted-foreground/30 mx-1" />
                      ID: {detection.id.slice(0,8)}
                    </div>
                  </div>
                </div>
              )) : (
                <div className="flex flex-col items-center justify-center py-10 text-center">
                  <div className="w-12 h-12 rounded-full bg-muted flex items-center justify-center mb-3">
                    <Activity className="w-6 h-6 text-muted-foreground" />
                  </div>
                  <p className="text-sm font-medium text-foreground">Waiting for live events</p>
                  <p className="text-xs text-muted-foreground mt-1">Detections will appear here</p>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
