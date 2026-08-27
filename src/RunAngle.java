// Parameterised AoA sweep macro for rear wing.
// The {{ANGLE}} token is substituted by sweep.py before each run.
//
// This version discovers every report in the simulation automatically,
// so any reports you add in the GUI are picked up without editing this file.

package macro;

import java.io.*;
import java.util.*;

import star.common.*;
import star.base.neo.*;
import star.base.report.*;
import star.meshing.*;

public class RunAngle extends StarMacro {

  // Substituted by the Python driver
  private static final double ANGLE = {{ANGLE}};

  // Names of the operations in the .sim. Change only if you rename them.
  private static final String TRANSFORM_OP = "Transform";
  private static final String ROTATE_CTRL  = "Rotate";
  private static final String SUBTRACT_OP  = "Subtract copy";
  private static final String MESH_OP      = "Automated Mesh copy";

  private static final String RESULTS_FILE = "sweep_results.csv";

  public void execute() {

    Simulation sim = getActiveSimulation();

    sim.println("");
    sim.println("=================================================");
    sim.println("  Angle of attack = " + ANGLE + " deg");
    sim.println("=================================================");

    // ---- 1. Set the rotation angle -------------------------------------
    TransformPartsOperation transform =
      ((TransformPartsOperation) sim.get(MeshOperationManager.class)
        .getObject(TRANSFORM_OP));

    RotationControl rotation =
      ((RotationControl) transform.getTransforms().getObject(ROTATE_CTRL));

    Units deg = ((Units) sim.getUnitsManager().getObject("deg"));

    rotation.getAngle().setValueAndUnits(ANGLE, deg);

    // ---- 2. Rebuild geometry -------------------------------------------
    sim.println("Rebuilding geometry...");
    transform.execute();

    SubtractPartsOperation subtract =
      ((SubtractPartsOperation) sim.get(MeshOperationManager.class)
        .getObject(SUBTRACT_OP));
    subtract.execute();

    // ---- 3. Remesh ------------------------------------------------------
    sim.println("Meshing...");
    AutoMeshOperation mesh =
      ((AutoMeshOperation) sim.get(MeshOperationManager.class)
        .getObject(MESH_OP));
    mesh.execute();

    // ---- 4. Clear and initialise ----------------------------------------
    Solution solution = sim.getSolution();
    solution.clearSolution(Solution.Clear.History,
                           Solution.Clear.Fields,
                           Solution.Clear.LagrangianDem);
    solution.initializeSolution();

    // ---- 5. Solve -------------------------------------------------------
    sim.println("Solving...");
    sim.getSimulationIterator().run();

    // ---- 6. Read every report in the simulation --------------------------
    // Sorted by name so the CSV columns are always in the same order.
    TreeMap<String, Double> values = new TreeMap<String, Double>();

    for (Report r : sim.getReportManager().getObjects()) {
      String name = r.getPresentationName();
      try {
        values.put(name, r.getReportMonitorValue());
      } catch (Exception e) {
        sim.println("  (skipped report '" + name + "': " + e.getMessage() + ")");
      }
    }

    sim.println("");
    sim.println("--- Results at " + ANGLE + " deg ---");
    for (Map.Entry<String, Double> e : values.entrySet()) {
      sim.println("  " + e.getKey() + " = " + e.getValue());
    }

    // ---- 7. Append to CSV -----------------------------------------------
    writeCsvRow(sim, ANGLE, values);

    // ---- 8. Save this case ----------------------------------------------
    sim.saveState("case_" + tag(ANGLE) + ".sim");

    sim.println("Done: " + ANGLE + " deg");
  }

  /**
   * Append one row. Writes the header from the report names if the file
   * is new. If the file already exists with a different set of reports,
   * the header is left alone and values are matched to it by name.
   */
  private void writeCsvRow(Simulation sim, double angle,
                           TreeMap<String, Double> values) {
    try {
      File f = new File(RESULTS_FILE);
      List<String> columns;

      if (f.exists()) {
        // Reuse the existing header so columns stay aligned across runs.
        BufferedReader br = new BufferedReader(new FileReader(f));
        String header = br.readLine();
        br.close();

        columns = new ArrayList<String>();
        if (header != null) {
          String[] parts = header.split(",");
          // skip the first column, which is angle_deg
          for (int i = 1; i < parts.length; i++) {
            columns.add(parts[i].trim());
          }
        }
      } else {
        columns = new ArrayList<String>(values.keySet());

        StringBuilder head = new StringBuilder("angle_deg");
        for (String c : columns) {
          head.append(",").append(c);
        }
        FileWriter hw = new FileWriter(f, false);
        hw.write(head.toString() + "\n");
        hw.close();
      }

      StringBuilder row = new StringBuilder(String.valueOf(angle));
      for (String c : columns) {
        Double v = values.get(c);
        row.append(",").append(v == null ? "" : String.valueOf(v));
      }

      FileWriter fw = new FileWriter(f, true);
      fw.write(row.toString() + "\n");
      fw.close();

      sim.println("Appended row to " + f.getAbsolutePath());

    } catch (IOException e) {
      sim.println("ERROR writing results file: " + e.getMessage());
    }
  }

  /** -3.0 becomes "m3", -3.5 becomes "m3p5", 6.0 becomes "p6".
   *  Decimals are preserved so non-integer angles do not overwrite. */
  private String tag(double a) {
    String mag = String.valueOf(Math.abs(a));
    if (mag.endsWith(".0")) {
      mag = mag.substring(0, mag.length() - 2);
    }
    return (a < 0 ? "m" : "p") + mag.replace(".", "p");
  }
}
