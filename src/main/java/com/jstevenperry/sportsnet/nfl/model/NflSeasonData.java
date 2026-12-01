/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.model;

import com.jstevenperry.sportsnet.framework.model.SeasonData;
import org.apache.commons.lang3.builder.EqualsBuilder;
import org.apache.commons.lang3.builder.HashCodeBuilder;

import java.util.ArrayList;
import java.util.List;

@SuppressWarnings("UnusedReturnValue")
public class NflSeasonData extends SeasonData {
    public static List<Double> asDoubleList(final NflSeasonData seasonData, final Double resultClass, final Boolean isTraining) {
        List<Double> ret = new ArrayList<>();

        // Offense
        ret.add(asDouble(seasonData.getPointsFor()));
        ret.add(asDouble(seasonData.getYards()));
        ret.add(asDouble(seasonData.getYardsPerPlay()));
        ret.add(asDouble(seasonData.getPlays()));
        ret.add(asDouble(seasonData.getTurnovers()));
        ret.add(asDouble(seasonData.getFumblesLost()));
        ret.add(asDouble(seasonData.getFirstDowns()));
        ret.add(asDouble(seasonData.getCompletedPasses()));
        ret.add(asDouble(seasonData.getPassAttempts()));
        ret.add(asDouble(seasonData.getYdPassing()));
        ret.add(asDouble(seasonData.getPassingTd()));
        ret.add(asDouble(seasonData.getInterceptions()));
        ret.add(asDouble(seasonData.getNetYdPerPassAtt()));
        ret.add(asDouble(seasonData.getPassing1d()));
        ret.add(asDouble(seasonData.getRushingAtt()));
        ret.add(asDouble(seasonData.getRushingYd()));
        ret.add(asDouble(seasonData.getRushingTd()));
        ret.add(asDouble(seasonData.getRushingYdPerAtt()));
        ret.add(asDouble(seasonData.getRushing1d()));
        ret.add(asDouble(seasonData.getPenalties()));
        ret.add(asDouble(seasonData.getPenaltyYd()));
        ret.add(asDouble(seasonData.getFirstDownsByPenalty()));
        ret.add(asDouble(seasonData.getDriveScorePct()));
        ret.add(asDouble(seasonData.getDriveOffensiveToPct()));
        ret.add((seasonData.getExpectedPtsByAllOffense()));

        // Defense
        ret.add(asDouble(seasonData.getPointsAgainst()));
        ret.add(asDouble(seasonData.getYardsAgainst()));
        ret.add(asDouble(seasonData.getTakeaways()));
        ret.add(asDouble(seasonData.getYardsPerPlayAgainst()));
        ret.add(asDouble(seasonData.getPlaysAgainst()));
        ret.add(asDouble(seasonData.getFirstDownsAgaint()));
        ret.add(asDouble(seasonData.getCompletedPassesAgainst()));
        ret.add(asDouble(seasonData.getYdPassingAgainst()));
        ret.add(asDouble(seasonData.getPassingTdAgainst()));
        ret.add(asDouble(seasonData.getPicks()));
        ret.add(asDouble(seasonData.getNetYdPerPassAttAgainst()));
        ret.add(asDouble(seasonData.getPassing1dAgainst()));
        ret.add(asDouble(seasonData.getRushingYdPerAttAgainst()));
        ret.add(asDouble(seasonData.getRushingYdAgainst()));
        ret.add(asDouble(seasonData.getRushingTdAgainst()));
        ret.add(asDouble(seasonData.getRushingYdPerAttAgainst()));
        ret.add(asDouble(seasonData.getRushing1dAgainst()));
        ret.add(asDouble(seasonData.getPenaltiesAgainst()));
        ret.add(asDouble(seasonData.getPenaltyYdAgainst()));
        ret.add(asDouble(seasonData.getFirstDownsByPenaltyAgainst()));
        ret.add(asDouble(seasonData.getDriveScorePctAgainst()));
        ret.add(asDouble(seasonData.getDriveOffensiveToPctAgainst()));
        ret.add((seasonData.getExpectedPtsByAllDefense()));

        if (isTraining) {
            ret.add(resultClass);
        }
        return ret;
    }

    public int getNumberOfFields() {
        return asDoubleList(new NflSeasonData(), 0.0, false).size();
    }

    public int getPointsFor() {
        return pointsFor;
    }

    public NflSeasonData setPointsFor(final int pointsFor) {
        this.pointsFor = pointsFor;
        return this;
    }

    public int getYards() {
        return yards;
    }

    public NflSeasonData setYards(final int yards) {
        this.yards = yards;
        return this;
    }

    public int getPlays() {
        return plays;
    }

    public NflSeasonData setPlays(final int plays) {
        this.plays = plays;
        return this;
    }

    public double getYardsPerPlay() {
        return yardsPerPlay;
    }

    public NflSeasonData setYardsPerPlay(final double yardsPerPlay) {
        this.yardsPerPlay = yardsPerPlay;
        return this;
    }

    public int getTurnovers() {
        return turnovers;
    }

    public NflSeasonData setTurnovers(final int turnovers) {
        this.turnovers = turnovers;
        return this;
    }

    public int getFumblesLost() {
        return fumblesLost;
    }

    public NflSeasonData setFumblesLost(final int fumblesLost) {
        this.fumblesLost = fumblesLost;
        return this;
    }

    public int getFirstDowns() {
        return firstDowns;
    }

    public NflSeasonData setFirstDowns(final int firstDowns) {
        this.firstDowns = firstDowns;
        return this;
    }

    public int getCompletedPasses() {
        return completedPasses;
    }

    public NflSeasonData setCompletedPasses(final int completedPasses) {
        this.completedPasses = completedPasses;
        return this;
    }

    public int getPassAttempts() {
        return passAttempts;
    }

    public NflSeasonData setPassAttempts(final int passAttempts) {
        this.passAttempts = passAttempts;
        return this;
    }

    public int getYdPassing() {
        return ydPassing;
    }

    public NflSeasonData setYdPassing(final int ydPassing) {
        this.ydPassing = ydPassing;
        return this;
    }

    public int getPassingTd() {
        return passingTd;
    }

    public NflSeasonData setPassingTd(final int passingTd) {
        this.passingTd = passingTd;
        return this;
    }

    public int getInterceptions() {
        return interceptions;
    }

    public NflSeasonData setInterceptions(final int interceptions) {
        this.interceptions = interceptions;
        return this;
    }

    public double getNetYdPerPassAtt() {
        return netYdPerPassAtt;
    }

    public NflSeasonData setNetYdPerPassAtt(final double netYdPerPassAtt) {
        this.netYdPerPassAtt = netYdPerPassAtt;
        return this;
    }

    public int getPassing1d() {
        return passing1d;
    }

    public NflSeasonData setPassing1d(final int passing1d) {
        this.passing1d = passing1d;
        return this;
    }

    public int getRushingAtt() {
        return rushingAtt;
    }

    public NflSeasonData setRushingAtt(final int rushingAtt) {
        this.rushingAtt = rushingAtt;
        return this;
    }

    public int getRushingYd() {
        return rushingYd;
    }

    public NflSeasonData setRushingYd(final int rushingYd) {
        this.rushingYd = rushingYd;
        return this;
    }

    public int getRushingTd() {
        return rushingTd;
    }

    public NflSeasonData setRushingTd(final int rushingTd) {
        this.rushingTd = rushingTd;
        return this;
    }

    public double getRushingYdPerAtt() {
        return rushingYdPerAtt;
    }

    public NflSeasonData setRushingYdPerAtt(final double rushingYdPerAtt) {
        this.rushingYdPerAtt = rushingYdPerAtt;
        return this;
    }

    public int getRushing1d() {
        return rushing1d;
    }

    public NflSeasonData setRushing1d(final int rushing1d) {
        this.rushing1d = rushing1d;
        return this;
    }

    public int getPenalties() {
        return penalties;
    }

    public NflSeasonData setPenalties(final int penalties) {
        this.penalties = penalties;
        return this;
    }

    public int getPenaltyYd() {
        return penaltyYd;
    }

    public NflSeasonData setPenaltyYd(final int penaltyYd) {
        this.penaltyYd = penaltyYd;
        return this;
    }

    public int getFirstDownsByPenalty() {
        return firstDownsByPenalty;
    }

    public NflSeasonData setFirstDownsByPenalty(final int firstDownsByPenalty) {
        this.firstDownsByPenalty = firstDownsByPenalty;
        return this;
    }

    public double getDriveScorePct() {
        return driveScorePct;
    }

    public NflSeasonData setDriveScorePct(final double driveScorePct) {
        this.driveScorePct = driveScorePct;
        return this;
    }

    public double getDriveOffensiveToPct() {
        return driveOffensiveToPct;
    }

    public NflSeasonData setDriveOffensiveToPct(final double driveOffensiveToPct) {
        this.driveOffensiveToPct = driveOffensiveToPct;
        return this;
    }

    public double getExpectedPtsByAllOffense() {
        return expectedPtsByAllOffense;
    }

    public NflSeasonData setExpectedPtsByAllOffense(final double expectedPtsByAllOffense) {
        this.expectedPtsByAllOffense = expectedPtsByAllOffense;
        return this;
    }

    public int getPointsAgainst() {
        return pointsAgainst;
    }

    public NflSeasonData setPointsAgainst(final int pointsAgainst) {
        this.pointsAgainst = pointsAgainst;
        return this;
    }

    public int getYardsAgainst() {
        return yardsAgainst;
    }

    public NflSeasonData setYardsAgainst(final int yardsAgainst) {
        this.yardsAgainst = yardsAgainst;
        return this;
    }

    public int getPlaysAgainst() {
        return playsAgainst;
    }

    public NflSeasonData setPlaysAgainst(final int playsAgainst) {
        this.playsAgainst = playsAgainst;
        return this;
    }

    public double getYardsPerPlayAgainst() {
        return yardsPerPlayAgainst;
    }

    public NflSeasonData setYardsPerPlayAgainst(final double yardsPerPlayAgainst) {
        this.yardsPerPlayAgainst = yardsPerPlayAgainst;
        return this;
    }

    public int getTakeaways() {
        return takeaways;
    }

    public NflSeasonData setTakeaways(final int takeaways) {
        this.takeaways = takeaways;
        return this;
    }

    public int getFirstDownsAgaint() {
        return firstDownsAgaint;
    }

    public NflSeasonData setFirstDownsAgaint(final int firstDownsAgaint) {
        this.firstDownsAgaint = firstDownsAgaint;
        return this;
    }

    public double getNetYdPerPassAttAgainst() {
        return netYdPerPassAttAgainst;
    }

    public NflSeasonData setNetYdPerPassAttAgainst(final double netYdPerPassAttAgainst) {
        this.netYdPerPassAttAgainst = netYdPerPassAttAgainst;
        return this;
    }

    public int getPassing1dAgainst() {
        return passing1dAgainst;
    }

    public NflSeasonData setPassing1dAgainst(final int passing1dAgainst) {
        this.passing1dAgainst = passing1dAgainst;
        return this;
    }

    public int getRushingYdAgainst() {
        return rushingYdAgainst;
    }

    public NflSeasonData setRushingYdAgainst(final int rushingYdAgainst) {
        this.rushingYdAgainst = rushingYdAgainst;
        return this;
    }

    public int getRushingTdAgainst() {
        return rushingTdAgainst;
    }

    public NflSeasonData setRushingTdAgainst(final int rushingTdAgainst) {
        this.rushingTdAgainst = rushingTdAgainst;
        return this;
    }

    public double getRushingYdPerAttAgainst() {
        return rushingYdPerAttAgainst;
    }

    public NflSeasonData setRushingYdPerAttAgainst(final double rushingYdPerAttAgainst) {
        this.rushingYdPerAttAgainst = rushingYdPerAttAgainst;
        return this;
    }

    public int getRushing1dAgainst() {
        return rushing1dAgainst;
    }

    public NflSeasonData setRushing1dAgainst(final int rushing1dAgainst) {
        this.rushing1dAgainst = rushing1dAgainst;
        return this;
    }

    public int getPenaltyYdAgainst() {
        return penaltyYdAgainst;
    }

    public NflSeasonData setPenaltyYdAgainst(final int penaltyYdAgainst) {
        this.penaltyYdAgainst = penaltyYdAgainst;
        return this;
    }

    public int getFirstDownsByPenaltyAgainst() {
        return firstDownsByPenaltyAgainst;
    }

    public NflSeasonData setFirstDownsByPenaltyAgainst(final int firstDownsByPenaltyAgainst) {
        this.firstDownsByPenaltyAgainst = firstDownsByPenaltyAgainst;
        return this;
    }

    public double getDriveScorePctAgainst() {
        return driveScorePctAgainst;
    }

    public NflSeasonData setDriveScorePctAgainst(final double driveScorePctAgainst) {
        this.driveScorePctAgainst = driveScorePctAgainst;
        return this;
    }

    public double getDriveOffensiveToPctAgainst() {
        return driveOffensiveToPctAgainst;
    }

    public NflSeasonData setDriveOffensiveToPctAgainst(final double driveOffensiveToPctAgainst) {
        this.driveOffensiveToPctAgainst = driveOffensiveToPctAgainst;
        return this;
    }

    public double getExpectedPtsByAllDefense() {
        return expectedPtsByAllDefense;
    }

    public NflSeasonData setExpectedPtsByAllDefense(final double expectedPtsByAllDefense) {
        this.expectedPtsByAllDefense = expectedPtsByAllDefense;
        return this;
    }

    public int getYdPassingAgainst() {
        return ydPassingAgainst;
    }

    public NflSeasonData setYdPassingAgainst(final int ydPassingAgainst) {
        this.ydPassingAgainst = ydPassingAgainst;
        return this;
    }

    public int getPassingTdAgainst() {
        return passingTdAgainst;
    }

    public NflSeasonData setPassingTdAgainst(final int passingTdAgainst) {
        this.passingTdAgainst = passingTdAgainst;
        return this;
    }

    public int getPicks() {
        return picks;
    }

    public NflSeasonData setPicks(final int picks) {
        this.picks = picks;
        return this;
    }

    public int getPenaltiesAgainst() {
        return penaltiesAgainst;
    }

    public NflSeasonData setPenaltiesAgainst(final int penaltiesAgainst) {
        this.penaltiesAgainst = penaltiesAgainst;
        return this;
    }

    public int getCompletedPassesAgainst() {
        return completedPassesAgainst;
    }

    public NflSeasonData setCompletedPassesAgainst(final int completedPassesAgainst) {
        this.completedPassesAgainst = completedPassesAgainst;
        return this;
    }

    // Team Offense
    int pointsFor;
    int yards;
    int plays;
    double yardsPerPlay;
    int turnovers;
    int fumblesLost;
    int firstDowns;
    int completedPasses;
    int passAttempts;
    int ydPassing;
    int passingTd;
    int interceptions;
    double netYdPerPassAtt;
    int passing1d;
    int rushingAtt;
    int rushingYd;
    int rushingTd;
    double rushingYdPerAtt;
    int rushing1d;
    int penalties;
    int penaltyYd;
    int firstDownsByPenalty;
    double driveScorePct;
    double driveOffensiveToPct;
    double expectedPtsByAllOffense;

    // Team Defense
    int pointsAgainst;
    int yardsAgainst;
    int playsAgainst;
    double yardsPerPlayAgainst;
    int takeaways;
    int firstDownsAgaint;
    double netYdPerPassAttAgainst;
    int completedPassesAgainst;
    int ydPassingAgainst;
    int passingTdAgainst;
    int picks;
    int passing1dAgainst;
    int rushingYdAgainst;
    int penaltiesAgainst;
    int rushingTdAgainst;
    double rushingYdPerAttAgainst;
    int rushing1dAgainst;
    int penaltyYdAgainst;
    int firstDownsByPenaltyAgainst;
    double driveScorePctAgainst;
    double driveOffensiveToPctAgainst;
    double expectedPtsByAllDefense;

    @Override
    public String toString() {
        return "NflSeasonData{" +
                "pointsFor=" + pointsFor +
                ", yards=" + yards +
                ", plays=" + plays +
                ", yardsPerPlay=" + yardsPerPlay +
                ", turnovers=" + turnovers +
                ", fumblesLost=" + fumblesLost +
                ", firstDowns=" + firstDowns +
                ", completedPasses=" + completedPasses +
                ", passAttempts=" + passAttempts +
                ", ydPassing=" + ydPassing +
                ", passingTd=" + passingTd +
                ", interceptions=" + interceptions +
                ", netYdPerPassAtt=" + netYdPerPassAtt +
                ", passing1d=" + passing1d +
                ", rushingAtt=" + rushingAtt +
                ", rushingYd=" + rushingYd +
                ", rushingTd=" + rushingTd +
                ", rushingYdPerAtt=" + rushingYdPerAtt +
                ", rushing1d=" + rushing1d +
                ", penalties=" + penalties +
                ", penaltyYd=" + penaltyYd +
                ", firstDownsByPenalty=" + firstDownsByPenalty +
                ", driveScorePct=" + driveScorePct +
                ", driveOffensiveToPct=" + driveOffensiveToPct +
                ", expectedPtsByAllOffense=" + expectedPtsByAllOffense +
                ", pointsAgainst=" + pointsAgainst +
                ", yardsAgainst=" + yardsAgainst +
                ", playsAgainst=" + playsAgainst +
                ", yardsPerPlayAgainst=" + yardsPerPlayAgainst +
                ", takeaways=" + takeaways +
                ", firstDownsAgaint=" + firstDownsAgaint +
                ", netYdPerPassAttAgainst=" + netYdPerPassAttAgainst +
                ", completedPassesAgainst=" + completedPassesAgainst +
                ", ydPassingAgainst=" + ydPassingAgainst +
                ", passingTdAgainst=" + passingTdAgainst +
                ", picks=" + picks +
                ", passing1dAgainst=" + passing1dAgainst +
                ", rushingYdAgainst=" + rushingYdAgainst +
                ", penaltiesAgainst=" + penaltiesAgainst +
                ", rushingTdAgainst=" + rushingTdAgainst +
                ", rushingYdPerAttAgainst=" + rushingYdPerAttAgainst +
                ", rushing1dAgainst=" + rushing1dAgainst +
                ", penaltyYdAgainst=" + penaltyYdAgainst +
                ", firstDownsByPenaltyAgainst=" + firstDownsByPenaltyAgainst +
                ", driveScorePctAgainst=" + driveScorePctAgainst +
                ", driveOffensiveToPctAgainst=" + driveOffensiveToPctAgainst +
                ", expectedPtsByAllDefense=" + expectedPtsByAllDefense +
                "} " + super.toString();
    }

    @Override
    public boolean equals(final Object o) {
        if (this == o) return true;

        if (o == null || getClass() != o.getClass()) return false;

        final NflSeasonData that = (NflSeasonData) o;

        return new EqualsBuilder().append(pointsFor, that.pointsFor).append(yards, that.yards).append(plays, that.plays)
                .append(yardsPerPlay, that.yardsPerPlay).append(turnovers, that.turnovers).append(fumblesLost, that.fumblesLost).append(firstDowns, that.firstDowns)
                .append(completedPasses, that.completedPasses).append(passAttempts, that.passAttempts).append(ydPassing, that.ydPassing).append(passingTd, that.passingTd)
                .append(interceptions, that.interceptions).append(netYdPerPassAtt, that.netYdPerPassAtt).append(passing1d, that.passing1d).append(rushingAtt, that.rushingAtt)
                .append(rushingYd, that.rushingYd).append(rushingTd, that.rushingTd).append(rushingYdPerAtt, that.rushingYdPerAtt).append(rushing1d, that.rushing1d)
                .append(penalties, that.penalties).append(penaltyYd, that.penaltyYd).append(firstDownsByPenalty, that.firstDownsByPenalty).append(driveScorePct, that.driveScorePct)
                .append(driveOffensiveToPct, that.driveOffensiveToPct).append(expectedPtsByAllOffense, that.expectedPtsByAllOffense).append(pointsAgainst, that.pointsAgainst)
                .append(yardsAgainst, that.yardsAgainst).append(playsAgainst, that.playsAgainst).append(yardsPerPlayAgainst, that.yardsPerPlayAgainst)
                .append(takeaways, that.takeaways)
                .append(firstDownsAgaint, that.firstDownsAgaint).append(netYdPerPassAttAgainst, that.netYdPerPassAttAgainst)
                .append(completedPassesAgainst, that.completedPassesAgainst)
                .append(ydPassingAgainst, that.ydPassingAgainst).append(passingTdAgainst, that.passingTdAgainst).append(picks, that.picks)
                .append(passing1dAgainst, that.passing1dAgainst).append(rushingYdAgainst, that.rushingYdAgainst).append(penaltiesAgainst, that.penaltiesAgainst)
                .append(rushingTdAgainst, that.rushingTdAgainst).append(rushingYdPerAttAgainst, that.rushingYdPerAttAgainst).append(rushing1dAgainst, that.rushing1dAgainst)
                .append(penaltyYdAgainst, that.penaltyYdAgainst).append(firstDownsByPenaltyAgainst, that.firstDownsByPenaltyAgainst)
                .append(driveScorePctAgainst, that.driveScorePctAgainst).append(driveOffensiveToPctAgainst, that.driveOffensiveToPctAgainst)
                .append(expectedPtsByAllDefense, that.expectedPtsByAllDefense).isEquals();
    }

    @Override
    public int hashCode() {
        return new HashCodeBuilder(17, 37).append(pointsFor).append(yards).append(plays).append(yardsPerPlay).append(turnovers).append(fumblesLost).append(firstDowns)
                .append(completedPasses).append(passAttempts).append(ydPassing).append(passingTd).append(interceptions).append(netYdPerPassAtt).append(passing1d).append(rushingAtt)
                .append(rushingYd).append(rushingTd).append(rushingYdPerAtt).append(rushing1d).append(penalties).append(penaltyYd).append(firstDownsByPenalty).append(driveScorePct)
                .append(driveOffensiveToPct).append(expectedPtsByAllOffense).append(pointsAgainst).append(yardsAgainst).append(playsAgainst).append(yardsPerPlayAgainst)
                .append(takeaways).append(firstDownsAgaint).append(netYdPerPassAttAgainst).append(completedPassesAgainst).append(ydPassingAgainst).append(passingTdAgainst)
                .append(picks).append(passing1dAgainst).append(rushingYdAgainst).append(penaltiesAgainst).append(rushingTdAgainst).append(rushingYdPerAttAgainst)
                .append(rushing1dAgainst).append(penaltyYdAgainst).append(firstDownsByPenaltyAgainst).append(driveScorePctAgainst).append(driveOffensiveToPctAgainst)
                .append(expectedPtsByAllDefense).toHashCode();
    }
}
