/*
 * Copyright 2015-2021, James Steven Perry. All rights reserved.
 */

package com.jstevenperry.sportsnet.nba.model;

import com.jstevenperry.sportsnet.framework.model.SeasonData;
import org.apache.commons.lang3.builder.EqualsBuilder;
import org.apache.commons.lang3.builder.HashCodeBuilder;

import java.util.ArrayList;
import java.util.List;

public class NbaSeasonData extends SeasonData {

    public static List<Double> seasonDataAsDoubleList(final NbaSeasonData seasonData, final Double resultClass, final boolean isTraining) {
        List<Double> ret = new ArrayList<>();
        // Common stats
        ret.add(asDouble(seasonData.getWonLostPercentage().doubleValue()));
        ret.add(asDouble(seasonData.getSimpleRatingSystem()));
        // Team Data
        ret.add(asDouble(seasonData.getTeamStatsRank()));
        ret.add(asDouble(seasonData.getGamesPlayed()));
        ret.add(asDouble(seasonData.getMinutesPlayed()));
        ret.add(asDouble(seasonData.getFieldGoals()));
        ret.add(asDouble(seasonData.getFieldGoalAtt()));
        ret.add(asDouble(seasonData.getThreePointers()));
        ret.add(asDouble(seasonData.getThreePointerAtt()));
        ret.add(asDouble(seasonData.getTwoPointers()));
        ret.add(asDouble(seasonData.getTwoPointerAtt()));
        ret.add(asDouble(seasonData.getFreeThrows()));
        ret.add(asDouble(seasonData.getFreeThrowAtt()));
        ret.add(asDouble(seasonData.getOffensiveRebounds()));
        ret.add(asDouble(seasonData.getDefensiveRebounds()));
        ret.add(asDouble(seasonData.getAssists()));
        ret.add(asDouble(seasonData.getSteals()));
        ret.add(asDouble(seasonData.getBlocks()));
        ret.add(asDouble(seasonData.getTurnovers()));
        ret.add(asDouble(seasonData.getFouls()));
        ret.add(asDouble(seasonData.getPoints()));
        // Opponent Data
        ret.add(asDouble(seasonData.getOppStatsRank()));
        ret.add(asDouble(seasonData.getOppGamesPlayed()));
        ret.add(asDouble(seasonData.getOppMinutesPlayed()));
        ret.add(asDouble(seasonData.getOppFieldGoals()));
        ret.add(asDouble(seasonData.getOppFieldGoalAtt()));
        ret.add(asDouble(seasonData.getOppThreePointers()));
        ret.add(asDouble(seasonData.getOppThreePointerAtt()));
        ret.add(asDouble(seasonData.getOppTwoPointers()));
        ret.add(asDouble(seasonData.getOppTwoPointerAtt()));
        ret.add(asDouble(seasonData.getOppFreeThrows()));
        ret.add(asDouble(seasonData.getOppFreeThrowAtt()));
        ret.add(asDouble(seasonData.getOppOffensiveRebounds()));
        ret.add(asDouble(seasonData.getOppDefensiveRebounds()));
        ret.add(asDouble(seasonData.getOppAssists()));
        ret.add(asDouble(seasonData.getOppSteals()));
        ret.add(asDouble(seasonData.getOppBlocks()));
        ret.add(asDouble(seasonData.getOppTurnovers()));
        ret.add(asDouble(seasonData.getOppFouls()));
        ret.add(asDouble(seasonData.getOppPoints()));
        // Advanced stats
        ret.add(asDouble(seasonData.getAge()));
        ret.add(asDouble(seasonData.getWins()));
        ret.add(asDouble(seasonData.getLosses()));
        ret.add(asDouble(seasonData.getPythagoreanWins()));
        ret.add(asDouble(seasonData.getPythagoreanLosses()));
        ret.add(asDouble(seasonData.getMarginOfVictory()));
        ret.add(asDouble(seasonData.getStrengthOfSchedule()));
        ret.add(asDouble(seasonData.getWinStrength()));
        ret.add(asDouble(seasonData.getPythagoreanWinStrength()));

        if (isTraining) {
            ret.add(resultClass);
        }

        return ret;
    }

    // Team stats
    int teamStatsRank;
    int gamesPlayed;
    int minutesPlayed;
    int fieldGoals;
    int fieldGoalAtt;
    int threePointers;
    int threePointerAtt;
    int twoPointers;
    int twoPointerAtt;
    int freeThrows;
    int freeThrowAtt;
    int offensiveRebounds;
    int defensiveRebounds;
    int assists;
    int steals;
    int blocks;
    int turnovers;
    int fouls;
    int points;
    // Opponent stats
    int oppStatsRank;
    int oppGamesPlayed;
    int oppMinutesPlayed;
    int oppFieldGoals;
    int oppFieldGoalAtt;
    int oppThreePointers;
    int oppThreePointerAtt;
    int oppTwoPointers;
    int oppTwoPointerAtt;
    int oppFreeThrows;
    int oppFreeThrowAtt;
    int oppOffensiveRebounds;
    int oppDefensiveRebounds;
    int oppAssists;
    int oppSteals;
    int oppBlocks;
    int oppTurnovers;
    int oppFouls;
    int oppPoints;
    // Advanced stats
    double age;
    int wins;
    int losses;
    int pythagoreanWins;
    int pythagoreanLosses;
    double strengthOfSchedule;
    double marginOfVictory;

    public int getTeamStatsRank() {
        return teamStatsRank;
    }

    public NbaSeasonData setTeamStatsRank(final int teamStatsRank) {
        this.teamStatsRank = teamStatsRank;
        return this;
    }

    public int getGamesPlayed() {
        return gamesPlayed;
    }

    public NbaSeasonData setGamesPlayed(final int gamesPlayed) {
        this.gamesPlayed = gamesPlayed;
        return this;
    }

    public int getMinutesPlayed() {
        return minutesPlayed;
    }

    public NbaSeasonData setMinutesPlayed(final int minutesPlayed) {
        this.minutesPlayed = minutesPlayed;
        return this;
    }

    public int getFieldGoals() {
        return fieldGoals;
    }

    public NbaSeasonData setFieldGoals(final int fieldGoals) {
        this.fieldGoals = fieldGoals;
        return this;
    }

    public int getFieldGoalAtt() {
        return fieldGoalAtt;
    }

    public NbaSeasonData setFieldGoalAtt(final int fieldGoalAtt) {
        this.fieldGoalAtt = fieldGoalAtt;
        return this;
    }

    public int getThreePointers() {
        return threePointers;
    }

    public NbaSeasonData setThreePointers(final int threePointers) {
        this.threePointers = threePointers;
        return this;
    }

    public int getThreePointerAtt() {
        return threePointerAtt;
    }

    public NbaSeasonData setThreePointerAtt(final int threePointerAtt) {
        this.threePointerAtt = threePointerAtt;
        return this;
    }

    public int getTwoPointers() {
        return twoPointers;
    }

    public NbaSeasonData setTwoPointers(final int twoPointers) {
        this.twoPointers = twoPointers;
        return this;
    }

    public int getTwoPointerAtt() {
        return twoPointerAtt;
    }

    public NbaSeasonData setTwoPointerAtt(final int twoPointerAtt) {
        this.twoPointerAtt = twoPointerAtt;
        return this;
    }

    public int getFreeThrows() {
        return freeThrows;
    }

    public NbaSeasonData setFreeThrows(final int freeThrows) {
        this.freeThrows = freeThrows;
        return this;
    }

    public int getFreeThrowAtt() {
        return freeThrowAtt;
    }

    public NbaSeasonData setFreeThrowAtt(final int freeThrowAtt) {
        this.freeThrowAtt = freeThrowAtt;
        return this;
    }

    public int getOffensiveRebounds() {
        return offensiveRebounds;
    }

    public NbaSeasonData setOffensiveRebounds(final int offensiveRebounds) {
        this.offensiveRebounds = offensiveRebounds;
        return this;
    }

    public int getDefensiveRebounds() {
        return defensiveRebounds;
    }

    public NbaSeasonData setDefensiveRebounds(final int defensiveRebounds) {
        this.defensiveRebounds = defensiveRebounds;
        return this;
    }

    public int getAssists() {
        return assists;
    }

    public NbaSeasonData setAssists(final int assists) {
        this.assists = assists;
        return this;
    }

    public int getSteals() {
        return steals;
    }

    public NbaSeasonData setSteals(final int steals) {
        this.steals = steals;
        return this;
    }

    public int getBlocks() {
        return blocks;
    }

    public NbaSeasonData setBlocks(final int blocks) {
        this.blocks = blocks;
        return this;
    }

    public int getTurnovers() {
        return turnovers;
    }

    public NbaSeasonData setTurnovers(final int turnovers) {
        this.turnovers = turnovers;
        return this;
    }

    public int getFouls() {
        return fouls;
    }

    public NbaSeasonData setFouls(final int fouls) {
        this.fouls = fouls;
        return this;
    }

    public int getPoints() {
        return points;
    }

    public NbaSeasonData setPoints(final int points) {
        this.points = points;
        return this;
    }

    public int getOppStatsRank() {
        return oppStatsRank;
    }

    public NbaSeasonData setOppStatsRank(final int oppStatsRank) {
        this.oppStatsRank = oppStatsRank;
        return this;
    }

    public int getOppGamesPlayed() {
        return oppGamesPlayed;
    }

    public NbaSeasonData setOppGamesPlayed(final int oppGamesPlayed) {
        this.oppGamesPlayed = oppGamesPlayed;
        return this;
    }

    public int getOppMinutesPlayed() {
        return oppMinutesPlayed;
    }

    public NbaSeasonData setOppMinutesPlayed(final int oppMinutesPlayed) {
        this.oppMinutesPlayed = oppMinutesPlayed;
        return this;
    }

    public int getOppFieldGoals() {
        return oppFieldGoals;
    }

    public NbaSeasonData setOppFieldGoals(final int oppFieldGoals) {
        this.oppFieldGoals = oppFieldGoals;
        return this;
    }

    public int getOppFieldGoalAtt() {
        return oppFieldGoalAtt;
    }

    public NbaSeasonData setOppFieldGoalAtt(final int oppFieldGoalAtt) {
        this.oppFieldGoalAtt = oppFieldGoalAtt;
        return this;
    }

    public int getOppThreePointers() {
        return oppThreePointers;
    }

    public NbaSeasonData setOppThreePointers(final int oppThreePointers) {
        this.oppThreePointers = oppThreePointers;
        return this;
    }

    public int getOppThreePointerAtt() {
        return oppThreePointerAtt;
    }

    public NbaSeasonData setOppThreePointerAtt(final int oppThreePointerAtt) {
        this.oppThreePointerAtt = oppThreePointerAtt;
        return this;
    }

    public int getOppTwoPointers() {
        return oppTwoPointers;
    }

    public NbaSeasonData setOppTwoPointers(final int oppTwoPointers) {
        this.oppTwoPointers = oppTwoPointers;
        return this;
    }

    public int getOppTwoPointerAtt() {
        return oppTwoPointerAtt;
    }

    public NbaSeasonData setOppTwoPointerAtt(final int oppTwoPointerAtt) {
        this.oppTwoPointerAtt = oppTwoPointerAtt;
        return this;
    }

    public int getOppFreeThrows() {
        return oppFreeThrows;
    }

    public NbaSeasonData setOppFreeThrows(final int oppFreeThrows) {
        this.oppFreeThrows = oppFreeThrows;
        return this;
    }

    public int getOppFreeThrowAtt() {
        return oppFreeThrowAtt;
    }

    public NbaSeasonData setOppFreeThrowAtt(final int oppFreeThrowAtt) {
        this.oppFreeThrowAtt = oppFreeThrowAtt;
        return this;
    }

    public int getOppOffensiveRebounds() {
        return oppOffensiveRebounds;
    }

    public NbaSeasonData setOppOffensiveRebounds(final int oppOffensiveRebounds) {
        this.oppOffensiveRebounds = oppOffensiveRebounds;
        return this;
    }

    public int getOppDefensiveRebounds() {
        return oppDefensiveRebounds;
    }

    public NbaSeasonData setOppDefensiveRebounds(final int oppDefensiveRebounds) {
        this.oppDefensiveRebounds = oppDefensiveRebounds;
        return this;
    }

    public int getOppAssists() {
        return oppAssists;
    }

    public NbaSeasonData setOppAssists(final int oppAssists) {
        this.oppAssists = oppAssists;
        return this;
    }

    public int getOppSteals() {
        return oppSteals;
    }

    public NbaSeasonData setOppSteals(final int oppSteals) {
        this.oppSteals = oppSteals;
        return this;
    }

    public int getOppBlocks() {
        return oppBlocks;
    }

    public NbaSeasonData setOppBlocks(final int oppBlocks) {
        this.oppBlocks = oppBlocks;
        return this;
    }

    public int getOppTurnovers() {
        return oppTurnovers;
    }

    public NbaSeasonData setOppTurnovers(final int oppTurnovers) {
        this.oppTurnovers = oppTurnovers;
        return this;
    }

    public int getOppFouls() {
        return oppFouls;
    }

    public NbaSeasonData setOppFouls(final int oppFouls) {
        this.oppFouls = oppFouls;
        return this;
    }

    public int getOppPoints() {
        return oppPoints;
    }

    public NbaSeasonData setOppPoints(final int oppPoints) {
        this.oppPoints = oppPoints;
        return this;
    }

    public double getAge() {
        return age;
    }

    public NbaSeasonData setAge(final double age) {
        this.age = age;
        return this;
    }

    public int getWins() {
        return wins;
    }

    public NbaSeasonData setWins(final int wins) {
        this.wins = wins;
        return this;
    }

    public int getLosses() {
        return losses;
    }

    public NbaSeasonData setLosses(final int losses) {
        this.losses = losses;
        return this;
    }

    public int getPythagoreanWins() {
        return pythagoreanWins;
    }

    public NbaSeasonData setPythagoreanWins(final int pythagoreanWins) {
        this.pythagoreanWins = pythagoreanWins;
        return this;
    }

    public int getPythagoreanLosses() {
        return pythagoreanLosses;
    }

    public NbaSeasonData setPythagoreanLosses(final int pythagoreanLosses) {
        this.pythagoreanLosses = pythagoreanLosses;
        return this;
    }

    public double getStrengthOfSchedule() {
        return strengthOfSchedule;
    }

    public NbaSeasonData setStrengthOfSchedule(final double strengthOfSchedule) {
        this.strengthOfSchedule = strengthOfSchedule;
        return this;
    }

    public double getMarginOfVictory() {
        return marginOfVictory;
    }

    public NbaSeasonData setMarginOfVictory(final double marginOfVictory) {
        this.marginOfVictory = marginOfVictory;
        return this;
    }

    public double getWinStrength() {
        if (wins > 0) {
            return getWins() * getStrengthOfSchedule();
        }
        return 0.0;
    }

    public double getPythagoreanWinStrength() {
        if (wins > 0) {
            return getPythagoreanWins() * getStrengthOfSchedule();
        }
        return 0.0;
    }

    public int getNumberOfFields() {
        return NbaSeasonData.seasonDataAsDoubleList(new NbaSeasonData(), 0.0, false).size();
    }

    @Override
    public boolean equals(final Object o) {
        if (this == o) return true;

        if (o == null || getClass() != o.getClass()) return false;

        final NbaSeasonData that = (NbaSeasonData) o;

        return new EqualsBuilder().append(teamStatsRank, that.teamStatsRank).append(gamesPlayed, that.gamesPlayed)
                .append(minutesPlayed, that.minutesPlayed).append(fieldGoals, that.fieldGoals).append(fieldGoalAtt, that.fieldGoalAtt).append(threePointers, that.threePointers)
                .append(threePointerAtt, that.threePointerAtt).append(twoPointers, that.twoPointers).append(twoPointerAtt, that.twoPointerAtt).append(freeThrows, that.freeThrows)
                .append(freeThrowAtt, that.freeThrowAtt).append(offensiveRebounds, that.offensiveRebounds).append(defensiveRebounds, that.defensiveRebounds)
                .append(assists, that.assists).append(steals, that.steals).append(blocks, that.blocks).append(turnovers, that.turnovers).append(fouls, that.fouls)
                .append(points, that.points).append(oppStatsRank, that.oppStatsRank).append(oppGamesPlayed, that.oppGamesPlayed).append(oppMinutesPlayed, that.oppMinutesPlayed)
                .append(oppFieldGoals, that.oppFieldGoals).append(oppFieldGoalAtt, that.oppFieldGoalAtt).append(oppThreePointers, that.oppThreePointers)
                .append(oppThreePointerAtt, that.oppThreePointerAtt).append(oppTwoPointers, that.oppTwoPointers).append(oppTwoPointerAtt, that.oppTwoPointerAtt)
                .append(oppFreeThrows, that.oppFreeThrows).append(oppFreeThrowAtt, that.oppFreeThrowAtt).append(oppOffensiveRebounds, that.oppOffensiveRebounds)
                .append(oppDefensiveRebounds, that.oppDefensiveRebounds).append(oppAssists, that.oppAssists).append(oppSteals, that.oppSteals).append(oppBlocks, that.oppBlocks)
                .append(oppTurnovers, that.oppTurnovers).append(oppFouls, that.oppFouls).append(oppPoints, that.oppPoints).append(age, that.age).append(wins, that.wins)
                .append(losses, that.losses).append(pythagoreanWins, that.pythagoreanWins).append(pythagoreanLosses, that.pythagoreanLosses)
                .append(strengthOfSchedule, that.strengthOfSchedule).append(marginOfVictory, that.marginOfVictory).isEquals();
    }

    @Override
    public int hashCode() {
        return new HashCodeBuilder(17, 37).append(teamStatsRank).append(gamesPlayed).append(minutesPlayed).append(fieldGoals).append(fieldGoalAtt).append(threePointers)
                .append(threePointerAtt).append(twoPointers).append(twoPointerAtt).append(freeThrows).append(freeThrowAtt).append(offensiveRebounds).append(defensiveRebounds)
                .append(assists).append(steals).append(blocks).append(turnovers).append(fouls).append(points).append(oppStatsRank).append(oppGamesPlayed).append(oppMinutesPlayed)
                .append(oppFieldGoals).append(oppFieldGoalAtt).append(oppThreePointers).append(oppThreePointerAtt).append(oppTwoPointers).append(oppTwoPointerAtt)
                .append(oppFreeThrows)
                .append(oppFreeThrowAtt).append(oppOffensiveRebounds).append(oppDefensiveRebounds).append(oppAssists).append(oppSteals).append(oppBlocks).append(oppTurnovers)
                .append(oppFouls).append(oppPoints).append(age).append(wins).append(losses).append(pythagoreanWins).append(pythagoreanLosses).append(strengthOfSchedule)
                .append(marginOfVictory).toHashCode();
    }

    @Override
    public String toString() {
        return "NbaSeasonData{" +
                "teamStatsRank=" + teamStatsRank +
                ", gamesPlayed=" + gamesPlayed +
                ", minutesPlayed=" + minutesPlayed +
                ", fieldGoals=" + fieldGoals +
                ", fieldGoalAtt=" + fieldGoalAtt +
                ", threePointers=" + threePointers +
                ", threePointerAtt=" + threePointerAtt +
                ", twoPointers=" + twoPointers +
                ", twoPointerAtt=" + twoPointerAtt +
                ", freeThrows=" + freeThrows +
                ", freeThrowAtt=" + freeThrowAtt +
                ", offensiveRebounds=" + offensiveRebounds +
                ", defensiveRebounds=" + defensiveRebounds +
                ", assists=" + assists +
                ", steals=" + steals +
                ", blocks=" + blocks +
                ", turnovers=" + turnovers +
                ", fouls=" + fouls +
                ", points=" + points +
                ", oppStatsRank=" + oppStatsRank +
                ", oppGamesPlayed=" + oppGamesPlayed +
                ", oppMinutesPlayed=" + oppMinutesPlayed +
                ", oppFieldGoals=" + oppFieldGoals +
                ", oppFieldGoalAtt=" + oppFieldGoalAtt +
                ", oppThreePointers=" + oppThreePointers +
                ", oppThreePointerAtt=" + oppThreePointerAtt +
                ", oppTwoPointers=" + oppTwoPointers +
                ", oppTwoPointerAtt=" + oppTwoPointerAtt +
                ", oppFreeThrows=" + oppFreeThrows +
                ", oppFreeThrowAtt=" + oppFreeThrowAtt +
                ", oppOffensiveRebounds=" + oppOffensiveRebounds +
                ", oppDefensiveRebounds=" + oppDefensiveRebounds +
                ", oppAssists=" + oppAssists +
                ", oppSteals=" + oppSteals +
                ", oppBlocks=" + oppBlocks +
                ", oppTurnovers=" + oppTurnovers +
                ", oppFouls=" + oppFouls +
                ", oppPoints=" + oppPoints +
                ", age=" + age +
                ", wins=" + wins +
                ", losses=" + losses +
                ", pythagoreanWins=" + pythagoreanWins +
                ", pythagoreanLosses=" + pythagoreanLosses +
                ", strengthOfSchedule=" + strengthOfSchedule +
                ", marginOfVictory=" + marginOfVictory +
                "} " + super.toString();
    }
}
